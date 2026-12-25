"""How much the stations are used: sessions, energy, and the hours in which cars are there.

A session belongs to the day on which it began, with all of its energy, by the clock in Germany as
everywhere else. Only the busy hours count each hour in which a car was there.
"""

import csv
import io
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import find_site
from chargeweave.ledger import harmless
from chargeweave.prices import MARKET
from chargeweave.problems import Problem, problems
from chargeweave.tenancy import InOrganisation

MOST_DAYS = 366
MOST_STATIONS = 10

type Step = Literal["day", "week", "month"]

# When the car was gone. A station that never said so may have a session without an end.
_SESSIONS = """
    sessions AS (
        SELECT station_id, site_id, started_at,
            (started_at AT TIME ZONE :zone)::date AS day,
            coalesce(meter_wh - meter_start_wh, 0) AS energy, returned_wh AS returned,
            greatest(started_at, CASE
                WHEN ended_at IS NOT NULL THEN ended_at
                WHEN abandoned THEN measured_at
                ELSE now()
            END) AS gone_at
        FROM charging_sessions JOIN stations ON stations.id = station_id
        WHERE charging_sessions.organisation_id = :organisation AND started_at < :end
            AND (CAST(:site AS uuid) IS NULL OR site_id = :site)
    )
"""

_FIGURES = """
    count(*) AS sessions, sum(energy) AS energy, sum(returned) AS returned,
    sum(extract(epoch FROM gone_at - started_at))::bigint AS seconds
"""

_USED = text(f"""
    WITH {_SESSIONS}
    SELECT day, site_id, station_id, {_FIGURES}
    FROM sessions WHERE started_at >= :begin
    GROUP BY GROUPING SETS ((day), (site_id), (station_id))
""")  # noqa: S608  # both are written above

_BEFORE = text(f"""
    WITH {_SESSIONS} SELECT {_FIGURES} FROM sessions WHERE started_at >= :begin
""")  # noqa: S608  # the same

_LINES = text(f"""
    WITH {_SESSIONS}
    SELECT day, sites.name AS site, {_FIGURES}
    FROM sessions JOIN sites ON sites.id = site_id WHERE started_at >= :begin
    GROUP BY day, site_id, sites.name ORDER BY day, sites.name, site_id
""")  # noqa: S608  # the same

# On average over all hours of that kind that have begun, also those without a car.
_HOURS = text(f"""
    WITH {_SESSIONS}, hours AS (
        SELECT hour, least(hour + interval '1 hour', now()) AS over
        FROM generate_series(
            CAST(:begin AS timestamptz), CAST(:end AS timestamptz) - interval '1 hour',
            interval '1 hour'
        ) AS hour
        WHERE hour < now()
    ), there AS (
        SELECT hour, sum(extract(epoch FROM
            least(gone_at, hour + interval '1 hour') - greatest(started_at, hour))) AS seconds
        FROM sessions CROSS JOIN generate_series(
            date_trunc('hour', greatest(started_at, :begin)),
            least(gone_at, :end) - interval '1 microsecond', interval '1 hour'
        ) AS hour
        WHERE gone_at > :begin GROUP BY hour
    )
    SELECT extract(isodow FROM hour AT TIME ZONE :zone)::int AS weekday,
        extract(hour FROM hour AT TIME ZONE :zone)::int AS hour,
        coalesce(sum(seconds), 0) / sum(extract(epoch FROM over - hour)) AS cars
    FROM hours LEFT JOIN there USING (hour) GROUP BY 1, 2 ORDER BY 1, 2
""")  # noqa: S608  # the same


class Usage(BaseModel):
    sessions: int = Field(0, description="Those that began then.")
    energy_wh: float = Field(0, description="What their cars got, also after that time.")
    returned_wh: float = Field(0, description="What they gave back. It isn't taken off the rest.")
    connected_seconds: int = Field(0, description="How long their cars were there.")


class PeriodUsage(Usage):
    begins_on: date = Field(description="Its first day in the report.")


class SiteUsage(Usage):
    site_id: UUID
    site: str


class StationUsage(Usage):
    station_id: UUID
    station: str


class BusyHour(BaseModel):
    weekday: int = Field(description="1 is Monday.")
    hour: int = Field(description="From 0 to 23, by the clock in Germany.")
    cars: float = Field(description="How many were there at the same time, on average.")


class UsageOut(BaseModel):
    first: date
    last: date
    total: Usage
    before: Usage = Field(description="The same number of days just before.")
    periods: list[PeriodUsage]
    sites: list[SiteUsage] = Field(description="Those with sessions, the most energy first.")
    stations: list[StationUsage] = Field(description=f"The {MOST_STATIONS} with the most energy.")
    hours: list[BusyHour] = Field(description="Those of the week that the report has reached.")


@dataclass(frozen=True)
class Days:
    first: date
    last: date


def _days(
    first: Annotated[date, Query(description="By the clock in Germany, as all days here.")],
    last: Annotated[date, Query(description=f"It counts too. At most {MOST_DAYS} days in all.")],
) -> Days:
    if not (first.year >= 2000 and last.year < 2100 and first <= last):
        raise Problem(422, "invalid", "The last day has to come after the first one.")
    if (last - first).days >= MOST_DAYS:
        raise Problem(422, "invalid", f"A report has at most {MOST_DAYS} days.")
    return Days(first, last)


type Asked = Annotated[Days, Depends(_days)]

router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Usage"])


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time(), MARKET)


async def _ask(
    db: AsyncSession, query: Any, organisation_id: UUID, days: Days, site_id: UUID | None
) -> list[Row[Any]]:
    values = {
        "organisation": organisation_id,
        "begin": _midnight(days.first),
        "end": _midnight(days.last + timedelta(days=1)),
        "site": site_id,
        "zone": MARKET.key,
    }
    return list(await db.execute(query, values))


def _figures(rows: Iterable[Row[Any]]) -> dict[str, Any]:
    rows = list(rows)
    return {
        "sessions": sum(row.sessions for row in rows),
        "energy_wh": sum(row.energy or 0 for row in rows),
        "returned_wh": sum(row.returned or 0 for row in rows),
        "connected_seconds": sum(row.seconds or 0 for row in rows),
    }


def _begin_of(day: date, step: Step, first: date) -> date:
    if step == "week":
        day -= timedelta(days=day.weekday())
    elif step == "month":
        day = day.replace(day=1)
    return max(day, first)


@router.get(
    "/usage",
    operation_id="getUsage",
    summary="How much the stations were used",
    responses=problems(401, 404, 422),
)
async def get_usage(
    tenant: InOrganisation, days: Asked, step: Step = "day", site_id: UUID | None = None
) -> UsageOut:
    length = days.last - days.first
    day_before = days.first - timedelta(days=1)
    async with tenant.as_anyone() as db:
        if site_id:
            await find_site(db, tenant.id, site_id)
        used = await _ask(db, _USED, tenant.id, days, site_id)
        earlier = Days(day_before - length, day_before)
        before = await _ask(db, _BEFORE, tenant.id, earlier, site_id)
        hours = await _ask(db, _HOURS, tenant.id, days, site_id)
        names = {
            row.id: row.name
            for row in await db.execute(
                text(
                    "SELECT id, name FROM sites WHERE organisation_id = :id"
                    " UNION ALL SELECT id, name FROM stations WHERE organisation_id = :id"
                ),
                {"id": tenant.id},
            )
        }
    by_day = [row for row in used if row.day]
    periods: dict[date, list[Row[Any]]] = defaultdict(list)
    for number in range(length.days + 1):
        # Also those without a session.
        periods[_begin_of(days.first + timedelta(days=number), step, days.first)] = []
    for row in by_day:
        periods[_begin_of(row.day, step, days.first)].append(row)
    most = sorted(used, key=lambda row: (-row.energy, -row.sessions))
    return UsageOut(
        first=days.first,
        last=days.last,
        total=Usage(**_figures(by_day)),
        before=Usage(**_figures(before)),
        periods=[PeriodUsage(begins_on=begin, **_figures(rows)) for begin, rows in periods.items()],
        sites=[
            SiteUsage(site_id=row.site_id, site=names[row.site_id], **_figures([row]))
            for row in most
            if row.site_id
        ],
        stations=[
            StationUsage(
                station_id=row.station_id, station=names[row.station_id], **_figures([row])
            )
            for row in most
            if row.station_id
        ][:MOST_STATIONS],
        hours=[BusyHour(weekday=row.weekday, hour=row.hour, cars=row.cars) for row in hours],
    )


@router.get(
    "/usage/export",
    operation_id="exportUsage",
    summary="The usage of each site on each day, as a table for other programs",
    description="CSV in UTF-8. Days without a session have no line.",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}} | problems(401, 404, 422),
)
async def export_usage(
    tenant: InOrganisation, days: Asked, site_id: UUID | None = None
) -> Response:
    async with tenant.as_anyone() as db:
        if site_id:
            await find_site(db, tenant.id, site_id)
        found = await _ask(db, _LINES, tenant.id, days, site_id)
    table = io.StringIO()
    rows = csv.writer(table)
    rows.writerow(["day", "site", "sessions", "energy_wh", "returned_wh", "connected_seconds"])
    rows.writerows(
        [row.day, harmless(row.site), row.sessions, row.energy, row.returned, row.seconds]
        for row in found
    )
    return Response(
        table.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="usage-{days.first}-{days.last}.csv"'
        },
    )
