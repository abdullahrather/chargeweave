"""How the stations do: sessions, energy, busy hours, revenue and uptime.

A session belongs to the day on which it began, with all of its energy, by the clock in Germany as
everywhere else. Only the busy hours count each hour in which a car was there.

Revenue is what the ledger says, by the day of the booking, and only for those who may see it.
Uptime is measured as in uptime.py.
"""

import csv
import io
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import find_site
from chargeweave.ledger import earned_by_day, harmless
from chargeweave.prices import MARKET
from chargeweave.pricing import Currency
from chargeweave.problems import Problem, problems
from chargeweave.tenancy import InOrganisation
from chargeweave.uptime import UptimeOfSites, uptime_between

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


class Earned(BaseModel):
    total: int = Field(0, description="In hundredths, with the tax.")
    tax: int = 0


class PeriodEarned(Earned):
    begins_on: date


class SiteEarned(Earned):
    site_id: UUID
    site: str = Field(description="Its name now, or one it had before it was deleted.")


class EarnedIn(Earned):
    currency: Currency
    before: Earned
    periods: list[PeriodEarned] = Field(description="The same ones as for the sessions.")
    sites: list[SiteEarned] = Field(description="What earned most without tax comes first.")


class UptimeInReport(UptimeOfSites):
    before: Decimal | None = Field(description="In percent, in the same number of days before.")


class UsageOut(BaseModel):
    first: date
    last: date
    total: Usage
    before: Usage = Field(description="The same number of days just before.")
    periods: list[PeriodUsage]
    sites: list[SiteUsage] = Field(description="Those with sessions, the most energy first.")
    stations: list[StationUsage] = Field(description=f"The {MOST_STATIONS} with the most energy.")
    hours: list[BusyHour] = Field(description="Those of the week that the report has reached.")
    revenue: list[EarnedIn] | None = Field(
        description="What was booked in the ledger on those days, for each currency, whenever the "
        "sessions began. Null without the permission business.see."
    )
    uptime: UptimeInReport


@dataclass(frozen=True)
class Days:
    first: date
    last: date

    @property
    def begin(self) -> datetime:
        return _midnight(self.first)

    @property
    def end(self) -> datetime:
        return _midnight(self.last + timedelta(days=1))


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
        "begin": days.begin,
        "end": days.end,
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
    summary="How the stations did: use, revenue and uptime",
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
        booked: list[Row[Any]] = []
        booked_before: list[Row[Any]] = []
        sees_money = "business.see" in tenant.permissions
        if sees_money:
            for asked, found in ((days, booked), (earlier, booked_before)):
                query = earned_by_day(tenant.id, asked.begin, asked.end, site_id)
                found.extend(await db.execute(query))
        up = await uptime_between(db, tenant.id, days.begin, days.end, site_id)
        up_before = await uptime_between(db, tenant.id, earlier.begin, earlier.end, site_id)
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
    periods = _in_periods(by_day, step, days)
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
        revenue=_revenue(booked, booked_before, step, days, names) if sees_money else None,
        uptime=UptimeInReport(**up.model_dump(), before=up_before.percent),
    )


def _in_periods(rows: Iterable[Row[Any]], step: Step, days: Days) -> dict[date, list[Row[Any]]]:
    """Also those without a row."""
    periods: dict[date, list[Row[Any]]] = {}
    for number in range((days.last - days.first).days + 1):
        periods[_begin_of(days.first + timedelta(days=number), step, days.first)] = []
    for row in rows:
        periods[_begin_of(row.day, step, days.first)].append(row)
    return periods


def _sum(rows: Iterable[Row[Any]]) -> dict[str, int]:
    rows = list(rows)
    return {"total": sum(row.total for row in rows), "tax": sum(row.tax for row in rows)}


def _revenue(
    booked: list[Row[Any]], before: list[Row[Any]], step: Step, days: Days, names: dict[UUID, str]
) -> list[EarnedIn]:
    report = []
    for currency in sorted({row.currency for row in (*booked, *before)}):
        rows = [row for row in booked if row.currency == currency]
        sites: dict[UUID, list[Row[Any]]] = defaultdict(list)
        for row in rows:
            sites[row.site_id].append(row)
        of_sites = [
            SiteEarned(site_id=site_id, site=names.get(site_id, found[-1].site), **_sum(found))
            for site_id, found in sites.items()
        ]
        report.append(
            EarnedIn(
                currency=currency,
                before=Earned(**_sum(row for row in before if row.currency == currency)),
                periods=[
                    PeriodEarned(begins_on=begin, **_sum(found))
                    for begin, found in _in_periods(rows, step, days).items()
                ],
                sites=sorted(of_sites, key=lambda one: one.tax - one.total),
                **_sum(rows),
            )
        )
    return report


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
