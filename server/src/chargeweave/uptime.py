"""How much of the time charging points could be used, and why not.

The database notes when a station is offline and when it, or one of its connectors, says that it is
faulted or unavailable: see migration 0053. The server's own login can only read that, so every
figure here can be traced to what the stations reported. The rest of the time counts as up, from
when a charging point was first heard of.

A charging point is down while its station is, or while all of its connectors are. What is down
during maintenance that was planned counts neither as up nor as down. Maintenance can only be
planned ahead, so nobody can make a bad month look better afterwards.
"""

import csv
import io
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from decimal import ROUND_DOWN, Decimal
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import Row, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import SILENCE, find_site, find_station
from chargeweave.ledger import after, begin_of, harmless
from chargeweave.models import Maintenance, Site, Station
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation

MOST_DOWNTIMES = 500

type Month = Annotated[
    str,
    Query(
        pattern=r"^20\d\d-(0[1-9]|1[0-2])$",
        description="Such as 2027-01, by the clock in Germany.",
    ),
]
type State = Literal["offline", "faulted", "unavailable"]

# Those of the organisation, site or station that touch the month.
_PERIODS = """
    months AS (
        SELECT tstzrange(:begin, greatest(:begin, least(:end, now()))) AS month
    ), chosen AS (
        SELECT stations.id, site_id, stations.name, sites.name AS site,
            connection_id, last_seen_at
        FROM stations JOIN sites ON sites.id = site_id
        WHERE stations.organisation_id = :organisation
            AND (CAST(:site AS uuid) IS NULL OR site_id = :site)
            AND (CAST(:station AS uuid) IS NULL OR stations.id = :station)
    ), periods AS (
        SELECT station_id, evse, connector, state, error, began_at, ended_at
        FROM downtimes JOIN chosen ON chosen.id = station_id
        WHERE organisation_id = :organisation AND began_at < :end
            AND (ended_at IS NULL OR ended_at > :begin)
        UNION ALL
        -- Connected, it seems, but it says nothing any more. It is noted once that is over.
        SELECT id, 0, 0, 'offline', NULL, last_seen_at, NULL FROM chosen
        WHERE connection_id IS NOT NULL AND last_seen_at <= now() - CAST(:silence AS interval)
            AND last_seen_at < :end
    )
"""

_POINTS = text(f"""
    WITH {_PERIODS}, stations_down AS (
        SELECT station_id, range_agg(tstzrange(began_at, ended_at)) AS down
        FROM periods WHERE evse = 0 GROUP BY station_id
    ), connectors_down AS (
        -- One that wasn't there yet doesn't make the charging point usable.
        SELECT station_id, evse, known_since, tstzmultirange(tstzrange(NULL, known_since))
            + coalesce(range_agg(tstzrange(began_at, ended_at))
                FILTER (WHERE began_at IS NOT NULL), '{{}}') AS down
        FROM connectors JOIN chosen ON chosen.id = station_id
        LEFT JOIN periods USING (station_id, evse, connector)
        WHERE organisation_id = :organisation
        GROUP BY station_id, evse, connector, known_since
    ), points AS (
        SELECT station_id, evse, min(known_since) AS since, range_intersect_agg(down) AS down
        FROM connectors_down GROUP BY station_id, evse
    ), planned AS (
        SELECT chosen.id AS station_id, range_agg(tstzrange(begins_at, ends_at)) AS during
        FROM chosen JOIN maintenance ON maintenance.site_id = chosen.site_id
            AND (maintenance.station_id IS NULL OR maintenance.station_id = chosen.id)
        WHERE organisation_id = :organisation AND begins_at < :end AND ends_at > :begin
        GROUP BY chosen.id
    ), measured AS (
        SELECT chosen.*, evse, since, whole, coalesce(during, '{{}}') AS during,
            (points.down + coalesce(stations_down.down, '{{}}')) * whole AS down
        FROM points JOIN chosen ON chosen.id = station_id
        CROSS JOIN months
        CROSS JOIN LATERAL (
            SELECT tstzmultirange(month * tstzrange(since, NULL)) AS whole
        ) AS part
        LEFT JOIN stations_down USING (station_id)
        LEFT JOIN planned USING (station_id)
    )
    SELECT id AS station_id, name AS station, site_id, site, evse,
        greatest(since, :begin) AS since,
        seconds(whole) - seconds(down) AS up,
        seconds(down - during) AS down,
        seconds(down * during) AS maintenance
    FROM measured WHERE NOT isempty(whole)
    ORDER BY site, site_id, name, id, evse
""")  # noqa: S608  # both are written above

_DOWNTIMES = text(f"""
    WITH {_PERIODS}
    SELECT station_id, name AS station, site, evse, connector, state, error, began_at, ended_at
    FROM periods JOIN chosen ON chosen.id = station_id
    ORDER BY began_at DESC, station_id, evse, connector LIMIT :most
""")  # noqa: S608  # the same


class Uptime(BaseModel):
    up_seconds: int
    down_seconds: int
    maintenance_seconds: int = Field(
        description="Down while maintenance was planned. Counts neither as up nor as down."
    )
    percent: Decimal | None = Field(
        description="Up, of the time that was up or down. Always rounded down, so 100 means all "
        "of it. Null if nothing was measured."
    )


class SiteUptime(Uptime):
    site_id: UUID
    site: str
    points: int


class UptimeOfSites(Uptime):
    points: int = Field(description="Charging points that were measured.")
    sites: list[SiteUptime]


class UptimeOut(UptimeOfSites):
    month: str


class PointUptime(Uptime):
    station_id: UUID
    station: str
    evse: int
    since: datetime = Field(description="It is measured from here on, in this month.")


class Downtime(BaseModel):
    state: State
    evse: int | None = Field(description="Null if it was the whole station.")
    connector: int | None
    error: str | None = Field(description="What the station said about it at first.")
    began_at: datetime
    ended_at: datetime | None


class NewMaintenance(BaseModel):
    site_id: UUID | None = Field(None, description="If it is for the site as a whole.")
    station_id: UUID | None = None
    begins_at: AwareDatetime | None = Field(None, description="Not in the past. Null: now.")
    ends_at: AwareDatetime
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

    @model_validator(mode="after")
    def _one_place(self) -> Self:
        if (self.site_id is None) == (self.station_id is None):
            raise ValueError("either a site or a station")
        return self


class MaintenanceOut(BaseModel):
    id: UUID
    site_id: UUID
    site: str
    station_id: UUID | None
    station: str | None
    begins_at: datetime
    ends_at: datetime
    reason: str


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Uptime"])


def _measure(rows: Iterable[Row[Any]]) -> dict[str, Any]:
    up = down = maintenance = 0
    for row in rows:
        up, down, maintenance = up + row.up, down + row.down, maintenance + row.maintenance
    percent = None
    if up + down:
        percent = (Decimal(100) * up / (up + down)).quantize(Decimal("0.01"), ROUND_DOWN)
    return {
        "up_seconds": up,
        "down_seconds": down,
        "maintenance_seconds": maintenance,
        "percent": percent,
    }


async def _ask(
    db: AsyncSession,
    query: Any,
    organisation_id: UUID,
    month: str,
    **more: Any,
) -> Sequence[Row[Any]]:
    return await _within(
        db, query, organisation_id, begin_of(month), begin_of(after(month)), **more
    )


async def _within(
    db: AsyncSession,
    query: Any,
    organisation_id: UUID,
    begin: datetime,
    end: datetime,
    *,
    site_id: UUID | None = None,
    station_id: UUID | None = None,
    **more: Any,
) -> Sequence[Row[Any]]:
    values = {
        "organisation": organisation_id,
        "begin": begin,
        "end": end,
        "silence": SILENCE,
        "site": site_id,
        "station": station_id,
    }
    return (await db.execute(query, values | more)).all()


@router.get(
    "/uptime",
    operation_id="getUptime",
    summary="How much of a month the charging points could be used, for each site",
    responses=problems(401, 404, 422),
)
async def get_uptime(tenant: InOrganisation, month: Month) -> UptimeOut:
    async with tenant.as_anyone() as db:
        rows = await _ask(db, _POINTS, tenant.id, month)
    return UptimeOut(month=month, **_by_site(rows))


async def uptime_between(
    db: AsyncSession,
    organisation_id: UUID,
    begin: datetime,
    end: datetime,
    site_id: UUID | None = None,
) -> UptimeOfSites:
    """The same for any time."""
    rows = await _within(db, _POINTS, organisation_id, begin, end, site_id=site_id)
    return UptimeOfSites(**_by_site(rows))


def _by_site(rows: Sequence[Row[Any]]) -> dict[str, Any]:
    sites = defaultdict(list)
    for row in rows:
        sites[row.site_id].append(row)
    return {
        "points": len(rows),
        "sites": [
            SiteUptime(site_id=site_id, site=points[0].site, points=len(points), **_measure(points))
            for site_id, points in sites.items()
        ],
        **_measure(rows),
    }


@router.get(
    "/sites/{site_id}/uptime",
    operation_id="getSiteUptime",
    summary="How much of a month each charging point of a site could be used",
    responses=problems(401, 404, 422),
)
async def get_site_uptime(tenant: InOrganisation, site_id: UUID, month: Month) -> list[PointUptime]:
    async with tenant.as_anyone() as db:
        await find_site(db, tenant.id, site_id)
        return _points(await _ask(db, _POINTS, tenant.id, month, site_id=site_id))


@router.get(
    "/stations/{station_id}/uptime",
    operation_id="getStationUptime",
    summary="How much of a month each charging point of a station could be used",
    responses=problems(401, 404, 422),
)
async def get_station_uptime(
    tenant: InOrganisation, station_id: UUID, month: Month
) -> list[PointUptime]:
    async with tenant.as_anyone() as db:
        await find_station(db, tenant.id, station_id)
        return _points(await _ask(db, _POINTS, tenant.id, month, station_id=station_id))


def _points(rows: Iterable[Row[Any]]) -> list[PointUptime]:
    return [
        PointUptime(
            station_id=row.station_id,
            station=row.station,
            evse=row.evse,
            since=row.since,
            **_measure([row]),
        )
        for row in rows
    ]


@router.get(
    "/stations/{station_id}/downtimes",
    operation_id="listDowntimes",
    summary="When a station or its connectors were out of use in a month, as they reported it",
    description=f"The latest first, {MOST_DOWNTIMES} at most. The export has all of them.",
    responses=problems(401, 404, 422),
)
async def list_downtimes(tenant: InOrganisation, station_id: UUID, month: Month) -> list[Downtime]:
    async with tenant.as_anyone() as db:
        await find_station(db, tenant.id, station_id)
        rows = await _ask(
            db, _DOWNTIMES, tenant.id, month, station_id=station_id, most=MOST_DOWNTIMES
        )
    return [
        Downtime(
            state=row.state,
            evse=row.evse or None,
            connector=row.connector or None,
            error=row.error,
            began_at=row.began_at,
            ended_at=row.ended_at,
        )
        for row in rows
    ]


@router.get(
    "/uptime/export",
    operation_id="exportUptime",
    summary="The uptime of a month, as a table for other programs",
    description="CSV in UTF-8.",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}} | problems(401, 404, 422),
)
async def export_uptime(
    tenant: InOrganisation,
    month: Month,
    lines: Annotated[
        Literal["points", "downtimes"],
        Query(
            description="One line for each charging point, or one for each time that a station or "
            "connector was out of use, which is what the figures are made of."
        ),
    ] = "points",
) -> Response:
    async with tenant.as_anyone() as db:
        if lines == "points":
            names = ["site", "station", "charging_point", "measured_since"]
            names += ["up_seconds", "down_seconds", "maintenance_seconds", "percent"]
            found = [
                [row.site, row.station, row.evse, _moment(row.since), *_measure([row]).values()]
                for row in await _ask(db, _POINTS, tenant.id, month)
            ]
        else:
            names = ["site", "station", "charging_point", "connector", "state", "error"]
            names += ["began_at", "ended_at"]
            found = [
                [
                    *(row.site, row.station, row.evse or None, row.connector or None),
                    *(row.state, row.error, _moment(row.began_at), _moment(row.ended_at)),
                ]
                for row in await _ask(db, _DOWNTIMES, tenant.id, month, most=None)
            ]
    table = io.StringIO()
    rows = csv.writer(table)
    rows.writerow(names)
    rows.writerows([harmless(v) if isinstance(v, str) else v for v in line] for line in found)
    return Response(
        table.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="uptime-{lines}-{month}.csv"'},
    )


def _moment(at: datetime | None) -> str | None:
    return at.astimezone(UTC).isoformat(timespec="seconds") if at else None


@router.get(
    "/maintenance",
    operation_id="listMaintenance",
    summary="Maintenance that is planned, or was in a month",
    description="Without a month: what isn't over yet, the next first.",
    responses=problems(401, 404, 422),
)
async def list_maintenance(
    tenant: InOrganisation, month: Month | None = None
) -> list[MaintenanceOut]:
    query = (
        select(Maintenance, Site.name, Station.name)
        .join(Site, Site.id == Maintenance.site_id)
        .outerjoin(Station, Station.id == Maintenance.station_id)
        .where(Maintenance.organisation_id == tenant.id)
        .order_by(Maintenance.begins_at, Maintenance.id)
    )
    if month:
        query = query.where(
            Maintenance.begins_at < begin_of(after(month)), Maintenance.ends_at > begin_of(month)
        )
    else:
        query = query.where(Maintenance.ends_at > datetime.now(UTC))
    async with tenant.as_anyone() as db:
        return [_describe(*row) for row in await db.execute(query)]


def _describe(planned: Maintenance, site: str, station: str | None) -> MaintenanceOut:
    return MaintenanceOut(
        id=planned.id,
        site_id=planned.site_id,
        site=site,
        station_id=planned.station_id,
        station=station,
        begins_at=planned.begins_at,
        ends_at=planned.ends_at,
        reason=planned.reason,
    )


@router.post(
    "/maintenance",
    status_code=201,
    operation_id="planMaintenance",
    summary="Plan maintenance of a site or a station (owners and operators)",
    description="What is down during it doesn't count as down. That's why it can't begin in the "
    "past (409 `not_planned_ahead`).",
    responses=problems(401, 403, 404, 409, 422),
)
async def plan_maintenance(tenant: InOrganisation, body: NewMaintenance) -> MaintenanceOut:
    async with tenant.may("upkeep.manage") as db:
        now = datetime.now(UTC)
        begins_at = body.begins_at or now
        if begins_at < now:
            raise Problem(409, "not_planned_ahead", "Maintenance can only be planned ahead.")
        if body.ends_at <= begins_at:
            raise Problem(409, "ends_too_early", "Maintenance has to end after it begins.")
        station = None
        if body.station_id:
            station = await find_station(db, tenant.id, body.station_id)
        site_id = station.site_id if station else body.site_id
        assert site_id  # noqa: S101  # it has one or the other
        site = await find_site(db, tenant.id, site_id)
        planned = Maintenance(
            organisation_id=tenant.id,
            site_id=site.id,
            station_id=station.id if station else None,
            begins_at=begins_at,
            ends_at=body.ends_at,
            reason=body.reason,
        )
        db.add(planned)
        await db.flush()
        name = station.name if station else site.name
        tenant.record(db, "maintenance.planned", name=name, reason=body.reason)
        return _describe(planned, site.name, station.name if station else None)


@router.delete(
    "/maintenance/{maintenance_id}",
    status_code=204,
    operation_id="endMaintenance",
    summary="Call off planned maintenance, or end it now (owners and operators)",
    description="What is over stays as it was (409 `over`).",
    responses=problems(401, 403, 404, 409, 422),
)
async def end_maintenance(tenant: InOrganisation, maintenance_id: UUID) -> None:
    async with tenant.may("upkeep.manage") as db:
        found = (
            await db.execute(
                select(Maintenance, Site.name, Station.name)
                .join(Site, Site.id == Maintenance.site_id)
                .outerjoin(Station, Station.id == Maintenance.station_id)
                .where(Maintenance.organisation_id == tenant.id, Maintenance.id == maintenance_id)
                .with_for_update(of=Maintenance)
            )
        ).one_or_none()
        if found is None:
            raise not_found()
        planned, site, station = found
        now = datetime.now(UTC)
        if planned.ends_at <= now:
            raise Problem(409, "over", "This maintenance is over already.")
        about = {"name": station or site, "reason": planned.reason}
        if planned.begins_at < now:
            planned.ends_at = now
            tenant.record(db, "maintenance.ended", **about)
        else:
            await db.delete(planned)
            tenant.record(db, "maintenance.called_off", **about)
