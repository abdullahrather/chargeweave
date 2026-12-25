"""Charging sessions: who sees them, and how."""

import math
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel, Field, field_validator
from sqlalchemy import Select, case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import announce, plan_soon
from chargeweave.models import (
    Card,
    ChargingPlan,
    ChargingSession,
    MeterReading,
    Partner,
    PartnerPermission,
    PowerReason,
    SessionCost,
    Site,
    Station,
    StationCommand,
    User,
    Vehicle,
)
from chargeweave.permissions import Permissions
from chargeweave.prices import QUARTER
from chargeweave.pricing import Currency
from chargeweave.problems import Problem, not_found, problems
from chargeweave.reasons import Reason
from chargeweave.tenancy import InOrganisation
from chargeweave.timetables import Source, need

# Nobody knows more than a week ahead when they leave.
FURTHEST = timedelta(days=7)


class Wish(BaseModel):
    """What the driver wants, so that the car can wait for cheap electricity."""

    leaves_at: AwareDatetime
    kwh: Annotated[int, Field(ge=1, le=500)] = Field(
        description="What the car should have got by then, since the session began."
    )


class WishIn(Wish):
    @field_validator("leaves_at")
    @classmethod
    def _soon(cls, leaves_at: datetime) -> datetime:
        if not timedelta() < leaves_at - datetime.now(UTC) <= FURTHEST:
            raise ValueError("not within the next days")
        return leaves_at


class WishChange(BaseModel):
    wish: WishIn | None = Field(
        description="Null: by the vehicle's timetable, or as usual at the site."
    )


class WishOut(BaseModel):
    leaves_at: datetime
    kwh: int = Field(description="What the car should have got by then, since the session began.")
    source: Source = Field(
        description="hand: said for this session. timetable: the vehicle's. site: as usual there."
    )
    percent: int | None = Field(
        description="How full the battery should be, if the timetable says that."
    )
    level_unknown: bool = Field(
        description="The station doesn't say how full the battery is, so it counts as empty."
    )


class Money(BaseModel):
    currency: Currency
    amount: int = Field(description="In hundredths of the currency, with the tax.")


class ChargingSessionOut(BaseModel):
    id: UUID
    station_id: UUID
    station: str = Field(description="The station's name.")
    evse: int | None
    connector: int | None
    card: str | None = Field(description="The label of the card it was started with, if known.")
    card_number: str | None = Field(
        description="Its number, if the card is not known. Only for owners and operators."
    )
    vehicle_id: UUID | None = Field(description="The vehicle the card belonged to then.")
    vehicle: str | None = Field(description="The vehicle's name.")
    person: str | None = Field(description="Who started it on the website.")
    partner: str | None = Field(description="The roaming partner whose driver it is.")
    started_at: datetime
    ended_at: datetime | None = Field(description="Null while it goes on.")
    stop_reason: str | None = Field(description="In the words of OCPP, such as EVDisconnected.")
    energy_wh: float | None = Field(description="What the car got so far.")
    power_w: float | None = Field(description="The last reading, while it goes on.")
    returned_wh: float = Field(
        description="What the car gave back so far. It isn't taken off `energy_wh`."
    )
    returned_w: float | None = Field(
        description="With how much power it gives something back, while the session goes on."
    )
    soc: float | None = Field(description="How full the car's battery is, in percent.")
    doubt: Literal["end_unknown", "reports_missing"] | None = Field(
        description="end_unknown: the next car came, but the station never reported the end."
        " reports_missing: not all of the station's reports have arrived."
    )
    cost: Money | None = Field(
        description="Null while it goes on, for a moment after its end, and without prices."
    )
    wish: WishOut | None = Field(
        description="Null when it is over, or when the car doesn't wait for cheap electricity."
    )
    waits_until: datetime | None = Field(
        description="When it is expected to go on, while it waits for cheap electricity."
    )


class ReadingOut(BaseModel):
    at: datetime
    energy_wh: float | None = Field(description="What the car got up to here.")
    power_w: float | None
    returned_wh: float | None = Field(description="What it gave back up to here.")
    returned_w: float | None
    soc: float | None = Field(description="How full the car's battery was, in percent.")


class PowerReasonOut(BaseModel):
    """What the car could take for some time, and what kept it from getting more."""

    since: datetime
    until: datetime | None = Field(description="Null while it is so.")
    reason: Reason = Field(
        description="`station`: it gives no more. `car`: it takes no more. `price`: so much is"
        " enough to get what it needs while electricity is cheap, with 0 it waits. `circuit`: one"
        " is full. `turn`: other cars charge first. `uncontrolled`: the station doesn't keep"
        " limits or can't be asked. `free`: it isn't on any circuit."
    )
    least_amps: int | None = Field(
        description="The least of what it could take from each phase in that time. Null if nobody"
        " limits it."
    )
    most_amps: int | None
    phases: int = Field(description="How many phases the car uses, as far as it has shown.")
    circuit: str | None = Field(description="The one that is full, for `circuit` and `turn`.")
    cars: int = Field(description="How many cars charge on it, at the end of that time.")
    others: int = Field(description="The amps that everything else on it counts with.")
    comes_first: bool = Field(
        description="Whether it got power before others, because it would have left without enough."
    )
    first: int = Field(description="How many of the cars on it came before this one for that.")


# More than a curve on a screen can show.
MOST_READINGS = 300

# Whatever happened there, the car is gone when the next one charges.
GOES_ON = ChargingSession.ended_at.is_(None) & ~ChargingSession.abandoned

ENDED_AT = case(
    (
        ChargingSession.abandoned,
        func.coalesce(
            ChargingSession.ended_at, ChargingSession.measured_at, ChargingSession.started_at
        ),
    ),
    else_=ChargingSession.ended_at,
)

_DOUBT = case(
    (ChargingSession.abandoned, "end_unknown"),
    (~ChargingSession.start_reported, "reports_missing"),
    # The numbers that arrived are not one unbroken row.
    (
        ChargingSession.received != func.int4multirange(func.range_merge(ChargingSession.received)),
        "reports_missing",
    ),
)


def _sessions(organisation_id: UUID) -> Select[*tuple[Any, ...]]:
    newest = (
        select(SessionCost.currency, SessionCost.total)
        .where(
            SessionCost.organisation_id == organisation_id,
            SessionCost.session_id == ChargingSession.id,
        )
        .order_by(SessionCost.id.desc())
        .limit(1)
        .lateral()
    )
    return (
        select(
            ChargingSession.id,
            ChargingSession.station_id,
            Station.name.label("station"),
            ChargingSession.evse,
            ChargingSession.connector,
            Card.label.label("card"),
            ChargingSession.vehicle_id,
            Vehicle.name.label("vehicle"),
            Vehicle.timetable,
            Vehicle.battery_kwh,
            User.name.label("person"),
            Partner.name.label("partner"),
            case(
                (
                    Card.id.is_(None)
                    & StationCommand.id.is_(None)
                    & ChargingSession.partner_permission_id.is_(None),
                    ChargingSession.card_number,
                )
            ).label("card_number"),
            ChargingSession.started_at,
            ENDED_AT.label("ended_at"),
            ChargingSession.stop_reason,
            (ChargingSession.meter_wh - ChargingSession.meter_start_wh).label("energy_wh"),
            case((GOES_ON, ChargingSession.power_w)).label("power_w"),
            ChargingSession.returned_wh,
            case((GOES_ON, ChargingSession.returned_w)).label("returned_w"),
            ChargingSession.kept_wh.label("kept_wh"),
            ChargingSession.soc,
            _DOUBT.label("doubt"),
            GOES_ON.label("goes_on"),
            ChargingSession.leaves_at,
            ChargingSession.wanted_kwh,
            Site.stay_hours,
            Site.stay_kwh,
            Station.site_id,
            ChargingPlan.amps.label("planned_amps"),
            ChargingPlan.starts_at.label("plan_starts_at"),
            ChargingPlan.quarters,
            newest.c.currency,
            newest.c.total,
        )
        .join(Station, Station.id == ChargingSession.station_id)
        .join(Site, Site.id == Station.site_id)
        .outerjoin(
            ChargingPlan,
            (ChargingPlan.session_id == ChargingSession.id) & (ChargingPlan.until > func.now()),
        )
        .outerjoin(
            Card,
            (Card.organisation_id == ChargingSession.organisation_id)
            & (Card.number == ChargingSession.card_number),
        )
        .outerjoin(Vehicle, Vehicle.id == ChargingSession.vehicle_id)
        .outerjoin(newest, GOES_ON.is_(False))
        .outerjoin(
            StationCommand,
            (StationCommand.station_id == ChargingSession.station_id)
            & (StationCommand.card_number == ChargingSession.card_number),
        )
        .outerjoin(User, User.id == StationCommand.asked_by)
        .outerjoin(PartnerPermission, PartnerPermission.id == ChargingSession.partner_permission_id)
        .outerjoin(Partner, Partner.id == PartnerPermission.partner_id)
        .where(ChargingSession.organisation_id == organisation_id)
    )


def _wish(row: Any) -> WishOut | None:
    if not row.goes_on:
        return None
    wanted = need(
        row,
        float(row.kept_wh or 0) / 1000,
        datetime.now(UTC),
        timetable=row.timetable,
        battery_kwh=row.battery_kwh,
        stay_hours=row.stay_hours,
        stay_kwh=row.stay_kwh,
    )
    if wanted is None:
        return None
    return WishOut(
        leaves_at=wanted.leaves_at,
        kwh=max(math.ceil(wanted.kwh), 0),
        source=wanted.source,
        percent=wanted.percent,
        level_unknown=wanted.level_unknown,
    )


def _waits_until(row: Any) -> datetime | None:
    if not row.goes_on or row.planned_amps != 0:
        return None
    # The first is the one that is going on.
    later = (number for number, amps in enumerate(row.quarters) if number and amps > 0)
    first = next(later, None)
    return None if first is None else row.plan_starts_at + first * QUARTER


def _shown(row: Any, permissions: Permissions) -> ChargingSessionOut:
    cost = row.total is not None and Money(currency=row.currency, amount=row.total)
    more = {"cost": cost or None, "wish": _wish(row), "waits_until": _waits_until(row)}
    session = ChargingSessionOut.model_validate({**row._mapping, **more})
    if "fleet.manage" not in permissions:
        session.card_number = None
    if "business.see" not in permissions:
        session.cost = session.card = session.partner = None
        session.vehicle_id = session.vehicle = None
    return session


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Charging"])


@router.get(
    "/charging-sessions",
    operation_id="listChargingSessions",
    summary="Charging sessions, newest first, of everything or one site, station or vehicle",
    responses=problems(401, 404, 422),
)
async def list_charging_sessions(
    tenant: InOrganisation,
    station_id: UUID | None = None,
    vehicle_id: UUID | None = None,
    site_id: UUID | None = None,
    ongoing: Annotated[bool, Query(description="Only those that go on right now.")] = False,
    before: Annotated[
        UUID | None, Query(description="The last session of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[ChargingSessionOut]:
    query = _sessions(tenant.id).order_by(ChargingSession.id.desc()).limit(limit)
    if station_id:
        query = query.where(ChargingSession.station_id == station_id)
    if vehicle_id:
        query = query.where(ChargingSession.vehicle_id == vehicle_id)
    if site_id:
        query = query.where(Station.site_id == site_id)
    if ongoing:
        query = query.where(GOES_ON)
    if before:
        query = query.where(ChargingSession.id < before)
    async with tenant.as_anyone() as db:
        return [_shown(row, tenant.permissions) for row in await db.execute(query)]


@router.get(
    "/charging-sessions/{session_id}",
    operation_id="getChargingSession",
    summary="One charging session",
    responses=problems(401, 404, 422),
)
async def get_charging_session(tenant: InOrganisation, session_id: UUID) -> ChargingSessionOut:
    async with tenant.as_anyone() as db:
        return _shown(await _one(db, tenant.id, session_id), tenant.permissions)


async def _one(db: AsyncSession, organisation_id: UUID, session_id: UUID) -> Any:
    query = _sessions(organisation_id).where(ChargingSession.id == session_id)
    row = (await db.execute(query)).one_or_none()
    if row is None:
        raise not_found()
    return row


@router.put(
    "/charging-sessions/{session_id}/wish",
    operation_id="setWish",
    summary="Say when a car leaves and what it needs until then (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_wish(
    tenant: InOrganisation, session_id: UUID, body: WishChange
) -> ChargingSessionOut:
    wish = body.wish
    async with tenant.may("fleet.manage") as db:
        row = await _one(db, tenant.id, session_id)
        if not row.goes_on:
            raise Problem(409, "session_over", "This charging session is already over.")
        await db.execute(
            update(ChargingSession)
            .where(ChargingSession.organisation_id == tenant.id, ChargingSession.id == session_id)
            .values(
                leaves_at=wish.leaves_at if wish else None, wanted_kwh=wish.kwh if wish else None
            )
        )
        await announce(db, [(tenant.id, row.station_id)])
        await plan_soon(db, tenant.id, row.site_id)
        return _shown(await _one(db, tenant.id, session_id), tenant.permissions)


@router.get(
    "/charging-sessions/{session_id}/readings",
    operation_id="listReadings",
    summary=f"What the meter said during a session, oldest first, at most about {MOST_READINGS}",
    description="Of longer sessions, readings are left out evenly. The first and the last stay.",
    responses=problems(401, 404, 422),
)
async def list_readings(tenant: InOrganisation, session_id: UUID) -> list[ReadingOut]:
    number = func.row_number().over(order_by=MeterReading.at)
    count = func.count().over()
    all_of_them = (
        select(
            MeterReading.at,
            (MeterReading.energy_wh - ChargingSession.meter_start_wh).label("energy_wh"),
            MeterReading.power_w,
            (
                MeterReading.returned_wh
                - ChargingSession.returned_meter_wh
                + ChargingSession.returned_wh
            ).label("returned_wh"),
            MeterReading.returned_w,
            MeterReading.soc,
            number.label("number"),
            # Which of the places on the curve it falls on.
            (number * MOST_READINGS // count).label("place"),
            ((number - 1) * MOST_READINGS // count).label("place_before"),
        )
        .join(ChargingSession, ChargingSession.id == MeterReading.session_id)
        .where(MeterReading.organisation_id == tenant.id, MeterReading.session_id == session_id)
        .subquery()
    )
    query = (
        select(all_of_them)
        .where((all_of_them.c.number == 1) | (all_of_them.c.place > all_of_them.c.place_before))
        .order_by(all_of_them.c.at)
    )
    async with tenant.as_anyone() as db:
        known = await db.scalar(
            select(ChargingSession.id).where(
                ChargingSession.organisation_id == tenant.id, ChargingSession.id == session_id
            )
        )
        if known is None:
            raise not_found()
        return [
            ReadingOut.model_validate(row, from_attributes=True) for row in await db.execute(query)
        ]


@router.get(
    "/charging-sessions/{session_id}/reasons",
    operation_id="listPowerReasons",
    summary="Why the car got the power it got, oldest first",
    description="Empty if its station was never on a circuit.",
    responses=problems(401, 404, 422),
)
async def list_power_reasons(tenant: InOrganisation, session_id: UUID) -> list[PowerReasonOut]:
    query = (
        select(PowerReason)
        .where(PowerReason.organisation_id == tenant.id, PowerReason.session_id == session_id)
        .order_by(PowerReason.at)
    )
    async with tenant.as_anyone() as db:
        session = await _one(db, tenant.id, session_id)
        found: list[PowerReasonOut] = []
        for one in await db.scalars(query):
            last = found[-1] if found else None
            if last:
                last.until = one.at
            if (
                last
                and last.least_amps is not None
                and last.most_amps is not None
                and one.amps is not None
                and (last.reason, last.circuit, last.phases, last.comes_first, last.first > 0)
                == (one.reason, one.circuit, one.phases, one.comes_first, one.first > 0)
            ):
                last.least_amps = min(last.least_amps, one.amps)
                last.most_amps = max(last.most_amps, one.amps)
                last.cars, last.others, last.first = one.cars, one.others, one.first
                last.until = None
                continue
            found.append(
                PowerReasonOut(
                    since=one.at,
                    until=None,
                    reason=cast(Reason, one.reason),
                    least_amps=one.amps,
                    most_amps=one.amps,
                    phases=one.phases,
                    circuit=one.circuit,
                    cars=one.cars,
                    others=one.others,
                    comes_first=one.comes_first,
                    first=one.first,
                )
            )
        if found:
            found[-1].until = session.ended_at
        return found
