"""Which vehicles will have enough when they leave.

The forecast takes the plan that waiting.py made, instead of guessing a second time. Without a plan
a car charges at once, and then the power it takes right now is all there is to go by.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, exists, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.charging import GOES_ON
from chargeweave.inventory import find_site
from chargeweave.models import (
    ChargingPlan,
    ChargingSession,
    Connector,
    Site,
    Station,
    Vehicle,
    sorted_as_read,
)
from chargeweave.optimising import LITTLE, VOLTS
from chargeweave.prices import QUARTER
from chargeweave.problems import problems
from chargeweave.tenancy import InOrganisation
from chargeweave.timetables import LOSSES, Need, Timetable, need
from chargeweave.waiting import FIRST

type State = Literal["ready", "on_track", "at_risk", "unknown", "away"]

HOUR = timedelta(hours=1)


@dataclass(frozen=True)
class Forecast:
    state: State
    ready_at: datetime | None = None
    short_kwh: float = 0


def forecast(
    missing: float,
    leaves_at: datetime,
    now: datetime,
    kw: float,
    planned: list[tuple[datetime, float]] | None = None,
) -> Forecast:
    """`planned` is the power in kW from each moment on, `kw` what counts without it. The last
    power goes on until the vehicle leaves."""
    if missing <= 0:
        return Forecast("ready")
    steps = planned or [(now, kw)]
    ends = [at for at, _ in steps[1:]] + [max(leaves_at, now)]
    for (at, power), end in zip(steps, ends, strict=True):
        begins, stops = max(at, now), min(end, leaves_at)
        gets = power * max((stops - begins) / HOUR, 0)
        if power < 0:
            # What it gives back it needs again, and more because some gets lost both ways.
            gets *= LOSSES**2
        if gets >= missing:
            return Forecast("on_track", begins + missing / power * HOUR)
        missing -= gets
    if missing < LITTLE:
        return Forecast("on_track", leaves_at)
    return Forecast("at_risk", short_kwh=missing)


@dataclass(frozen=True)
class Readiness:
    """A vehicle, the session it has right now if any, and how that will end."""

    row: Any
    need: Need | None
    forecast: Forecast


async def look_ahead(
    db: AsyncSession, organisation_id: UUID, which: ColumnElement[bool], now: datetime
) -> list[Readiness]:
    stopped = exists().where(
        Connector.station_id == ChargingSession.station_id,
        Connector.evse == ChargingSession.evse,
        Connector.status == "suspended_by_car",
    )
    rows = await db.execute(
        select(
            Vehicle.id,
            Vehicle.name,
            Vehicle.timetable,
            Vehicle.battery_kwh,
            ChargingSession.id.label("session_id"),
            ChargingSession.started_at,
            ChargingSession.leaves_at,
            ChargingSession.wanted_kwh,
            ChargingSession.soc,
            ChargingSession.power_w,
            ChargingSession.amps,
            ChargingSession.kept_wh.label("got_wh"),
            stopped.label("stopped"),
            Station.id.label("station_id"),
            Station.name.label("station"),
            Station.site_id,
            Site.stay_hours,
            Site.stay_kwh,
            ChargingPlan.starts_at.label("plan_starts_at"),
            ChargingPlan.quarters,
            func.coalesce(ChargingPlan.comes_first, false()).label("comes_first"),
            # Whole amps from each phase.
            func.length(ChargingPlan.car_phases).label("phases"),
        )
        .outerjoin(
            ChargingSession,
            (ChargingSession.organisation_id == organisation_id)
            & (ChargingSession.vehicle_id == Vehicle.id)
            & GOES_ON,
        )
        .outerjoin(Station, Station.id == ChargingSession.station_id)
        .outerjoin(Site, Site.id == Station.site_id)
        .outerjoin(
            ChargingPlan,
            (ChargingPlan.session_id == ChargingSession.id) & (ChargingPlan.until > now),
        )
        .where(Vehicle.organisation_id == organisation_id, which)
        .order_by(sorted_as_read(Vehicle.name), ChargingSession.started_at, ChargingSession.id)
    )
    # Of two sessions at once, the newer one.
    return [_look_ahead(row, now) for row in {row.id: row for row in rows}.values()]


def _look_ahead(row: Any, now: datetime) -> Readiness:
    if row.session_id is None:
        table = Timetable.model_validate(row.timetable) if row.timetable else None
        leaves_at = table.next_departure(now) if table else None
        # What it needs only shows once it is plugged in.
        wanted = Need(leaves_at, 0, "timetable", table.percent) if table and leaves_at else None
        return Readiness(row, wanted, Forecast("away"))
    got = float(row.got_wh or 0) / 1000
    wanted = need(
        row,
        got,
        now,
        timetable=row.timetable,
        battery_kwh=row.battery_kwh,
        stay_hours=row.stay_hours,
        stay_kwh=row.stay_kwh,
    )
    if wanted is None:
        return Readiness(row, None, Forecast("unknown"))
    missing = wanted.kwh - got
    if row.stopped and wanted.level_unknown:
        # The car takes no more, and nobody knows its level: most likely it is full.
        return Readiness(row, wanted, Forecast("ready"))
    planned = None
    if row.quarters:
        watts = VOLTS * row.phases
        planned = [
            (row.plan_starts_at + number * QUARTER, amps * watts / 1000)
            for number, amps in enumerate(row.quarters)
        ]
    elif row.got_wh is None or now - row.started_at < FIRST:
        # The first readings say little, and not yet how full the battery is.
        return Readiness(row, wanted, Forecast("unknown"))
    kw = 0 if row.stopped else _kw(row)
    return Readiness(row, wanted, forecast(missing, wanted.leaves_at, now, kw, planned))


def _kw(row: Any) -> float:
    if row.power_w is not None:
        return float(row.power_w) / 1000
    # Some stations only say how much current flows.
    return float(sum(row.amps or [])) * VOLTS / 1000


async def at_risk(db: AsyncSession, organisation_id: UUID, minutes: int) -> list[dict[str, str]]:
    """The stations where a vehicle charges that leaves soon without enough, for alarms.py."""
    now = datetime.now(UTC)
    found = await look_ahead(db, organisation_id, ChargingSession.id.is_not(None), now)
    return [
        {
            "site_id": str(one.row.site_id),
            "station_id": str(one.row.station_id),
            "detail": one.row.name,
        }
        for one in found
        if one.forecast.state == "at_risk"
        and one.need
        # What is usual at a site is only a guess.
        and one.need.source != "site"
        and one.need.leaves_at - now <= timedelta(minutes=minutes)
    ]


class ReadinessOut(BaseModel):
    vehicle_id: UUID
    vehicle: str
    leaves_at: datetime | None = Field(
        description="Null if nobody knows, or not within the next week."
    )
    state: State = Field(
        description="ready: it has enough. on_track: it will. at_risk: it won't. unknown: nobody"
        " can tell yet, or it needs nothing in particular. away: it isn't plugged in."
    )
    ready_at: datetime | None = Field(description="When it has enough, for `on_track`.")
    short_kwh: float = Field(description="What it will miss when it leaves, for `at_risk`.")
    comes_first: bool = Field(
        description="Whether it gets power before others, or it wouldn't have enough."
    )
    percent: int | None = Field(description="How full it should be, if its timetable says that.")
    level_unknown: bool = Field(
        description="The station doesn't say how full the battery is, so it counts as empty."
    )
    soc: float | None = Field(description="How full its battery is, in percent.")
    session_id: UUID | None
    station_id: UUID | None
    station: str | None


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Vehicles"])


@router.get(
    "/sites/{site_id}/readiness",
    operation_id="getReadiness",
    summary="Which vehicles will have enough when they leave, by departure",
    description="Those that usually charge at the site, and others that charge there right now.",
    responses=problems(401, 404, 422),
)
async def get_readiness(tenant: InOrganisation, site_id: UUID) -> list[ReadinessOut]:
    async with tenant.may("business.see") as db:
        await find_site(db, tenant.id, site_id)
        here = or_(Vehicle.site_id == site_id, Station.site_id == site_id)
        found = await look_ahead(db, tenant.id, here, datetime.now(UTC))
        never = datetime.max.replace(tzinfo=UTC)
        found.sort(key=lambda one: one.need.leaves_at if one.need else never)
        return [
            ReadinessOut(
                vehicle_id=one.row.id,
                vehicle=one.row.name,
                leaves_at=one.need.leaves_at if one.need else None,
                state=one.forecast.state,
                ready_at=one.forecast.ready_at,
                short_kwh=round(one.forecast.short_kwh, 1),
                comes_first=one.row.comes_first,
                percent=one.need.percent if one.need else None,
                level_unknown=one.need.level_unknown if one.need else False,
                soc=one.row.soc,
                session_id=one.row.session_id,
                station_id=one.row.station_id,
                station=one.row.station,
            )
            for one in found
        ]
