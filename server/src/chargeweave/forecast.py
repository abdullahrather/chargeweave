"""How much energy a site will need in the next days, from what it needed in the weeks before.

There are two ways to say it. The simple one: each hour will be like the same hour a week ago. The
other one takes the mean of up to eight weeks, where each week counts less than the one after it.
Both are tried on the last weeks, of which they are only told what came before, and the one that
was closer makes the forecast. The answer says how far off both were.

Hours are those of the clock in Germany, so that a day compares with a day also when the clocks
change. The hour that comes twice in October counts as one.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import find_site
from chargeweave.prices import MARKET
from chargeweave.problems import problems
from chargeweave.tenancy import InOrganisation

HOURS = 7 * 24
# The mean is taken of this many weeks, and each counts this much of the one after it.
MEMORY = 8
FADING = 0.8
# So many weeks are used to try the two ways, each with at least FEWEST weeks before it.
TRIALS = 4
FEWEST = 2
NEEDED = 2 + FEWEST

type Method = Literal["mean", "last_week"]
# The kWh of each hour of seven days. Weeks are in a list with the latest first.
type Week = Sequence[float]

# Between two readings the energy counts as flowing evenly.
_TAKEN = text("""
    WITH chosen AS (
        SELECT charging_sessions.id, started_at, ended_at, measured_at, meter_start_wh, meter_wh
        FROM charging_sessions JOIN stations ON stations.id = station_id
        WHERE charging_sessions.organisation_id = :organisation AND site_id = :site
            AND started_at < :end AND (ended_at IS NULL OR ended_at > :begin)
    ), points AS (
        SELECT id, started_at AS at, meter_start_wh AS wh FROM chosen
        UNION ALL
        SELECT id, at, energy_wh FROM chosen JOIN meter_readings ON session_id = id
        WHERE organisation_id = :organisation
        UNION ALL
        SELECT id, coalesce(ended_at, measured_at), meter_wh FROM chosen
    ), steps AS (
        SELECT at, lag(at) OVER session AS before, wh - lag(wh) OVER session AS wh
        FROM points WHERE at IS NOT NULL AND wh IS NOT NULL
        WINDOW session AS (PARTITION BY id ORDER BY at, wh)
    )
    SELECT (hour AT TIME ZONE :zone)::date AS day,
        extract(hour FROM hour AT TIME ZONE :zone)::int AS hour,
        sum(CASE WHEN at = before THEN wh ELSE wh * extract(epoch FROM
            least(at, hour + interval '1 hour') - greatest(before, hour))
            / extract(epoch FROM at - before) END) / 1000 AS kwh
    FROM steps CROSS JOIN generate_series(
        date_trunc('hour', before),
        greatest(date_trunc('hour', before), at - interval '1 microsecond'), interval '1 hour'
    ) AS hour
    WHERE wh > 0 AND at > :begin AND before < :end GROUP BY 1, 2
""")

_FIRST = text("""
    SELECT (started_at AT TIME ZONE :zone)::date
    FROM charging_sessions JOIN stations ON stations.id = station_id
    WHERE charging_sessions.organisation_id = :organisation AND site_id = :site
    ORDER BY started_at LIMIT 1
""")


@dataclass(frozen=True)
class Made:
    method: Method
    week: Week
    # How far off each hour was on average, for both ways.
    mean_off: float
    last_week_off: float
    trials: int


def mean_of(weeks: Sequence[Week]) -> Week:
    """The latest one comes first and counts most."""
    weights = [FADING**age for age in range(min(len(weeks), MEMORY))]
    return [
        sum(weight * week[hour] for weight, week in zip(weights, weeks, strict=False))
        / sum(weights)
        for hour in range(HOURS)
    ]


def _off(guess: Week, real: Week) -> float:
    return sum(abs(one - other) for one, other in zip(guess, real, strict=True)) / HOURS


def make(weeks: Sequence[Week]) -> Made | None:
    """The next week, or nothing if there are too few weeks to try the ways on."""
    if len(weeks) < NEEDED:
        return None
    trials = min(TRIALS, len(weeks) - FEWEST)
    # What came before a week is what follows in the list.
    by_mean = sum(_off(mean_of(weeks[i + 1 :]), weeks[i]) for i in range(trials)) / trials
    by_last = sum(_off(weeks[i + 1], weeks[i]) for i in range(trials)) / trials
    better = by_mean < by_last
    return Made(
        "mean" if better else "last_week",
        mean_of(weeks) if better else weeks[0],
        by_mean,
        by_last,
        trials,
    )


async def past_weeks(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, today: date
) -> list[Week]:
    """The whole weeks up to yesterday since the first car came."""
    asked = {"organisation": organisation_id, "site": site_id, "zone": MARKET.key}
    first: date | None = await db.scalar(_FIRST, asked)
    if first is None:
        return []
    count = min((today - first).days // 7, TRIALS + MEMORY)
    begin = today - timedelta(weeks=count)
    times = {"begin": _midnight(begin), "end": _midnight(today)}
    weeks: list[list[float]] = [[0.0] * HOURS for _ in range(count)]
    for day, hour, kwh in await db.execute(_TAKEN, asked | times):
        if begin <= day < today:
            week, weekday = divmod((day - begin).days, 7)
            weeks[count - 1 - week][weekday * 24 + hour] += float(kwh)
    return list(weeks)


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time(), MARKET)


class ForecastDay(BaseModel):
    day: date
    kwh: float
    hours: list[float] = Field(description="The kWh of each hour from 0:00, always 24 of them.")


class Forecast(BaseModel):
    weeks: int = Field(description="How many whole weeks up to yesterday it could look at.")
    weeks_needed: int = Field(description="With fewer there is no forecast.")
    method: Method | None = Field(
        default=None,
        description="`mean`: of up to eight weeks, the latest counting most. `last_week`: each "
        "hour as a week before, because that was closer. Null if there is no forecast.",
    )
    tried_on_weeks: int = Field(
        default=0, description="The latest ones, told only what came before them."
    )
    mean_off_kwh: float | None = Field(
        default=None, description="How far off an hour was on average by `mean`."
    )
    last_week_off_kwh: float | None = Field(default=None, description="The same by `last_week`.")
    days: list[ForecastDay] = Field(
        default=[], description="Seven from today, or none without a forecast."
    )


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Usage"])


@router.get(
    "/sites/{site_id}/forecast",
    operation_id="getForecast",
    summary="How much energy a site will probably need in the next days",
    description="From its own past weeks only. It knows nothing of holidays, the weather or "
    "stations that are still to come. Hours are those of the clock in Germany.",
    responses=problems(401, 404, 422),
)
async def get_forecast(tenant: InOrganisation, site_id: UUID) -> Forecast:
    today = datetime.now(MARKET).date()
    async with tenant.as_anyone() as db:
        await find_site(db, tenant.id, site_id)
        weeks = await past_weeks(db, tenant.id, site_id, today)
    made = make(weeks)
    if made is None:
        return Forecast(weeks=len(weeks), weeks_needed=NEEDED)
    days = [made.week[start : start + 24] for start in range(0, HOURS, 24)]
    return Forecast(
        weeks=len(weeks),
        weeks_needed=NEEDED,
        method=made.method,
        tried_on_weeks=made.trials,
        mean_off_kwh=round(made.mean_off, 3),
        last_week_off_kwh=round(made.last_week_off, 3),
        days=[
            ForecastDay(
                day=today + timedelta(days=number),
                kwh=round(sum(hours), 3),
                hours=[round(kwh, 3) for kwh in hours],
            )
            for number, hours in enumerate(days)
        ],
    )
