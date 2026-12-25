"""What a site would need if more cars came: charging points, and power from the grid.

The cars of the last four weeks come once more, each as long and with as much energy as it did, and
some of them twice or more often. First they look for a free charging point; who would have to wait
too long drives on. Those that found one then share what the connection gives.

Two things nobody can see in the past: cars that found no free charging point then, and what else
hangs on the connection. So the answer is what charging alone needs, and rather too little than too
much for a site that is full today.
"""

import asyncio
import heapq
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import find_site
from chargeweave.optimising import VOLTS
from chargeweave.prices import MARKET, midnight
from chargeweave.problems import problems
from chargeweave.tenancy import InOrganisation

MOST_DAYS = 28
FEWEST_DAYS = 7
SLOTS = 4  # in an hour
# So many times the additional cars are drawn anew, because it depends on which of them come twice.
DRAWS = 3
# Of the cars, at most this share may drive on or leave without enough.
FEW = 0.02
# A car lacks something if it is more than this.
ENOUGH_KWH = 0.5
MOST_POINTS = 1000
# Fuses as they are sold, in amps for each of three phases.
FUSES: tuple[int, ...] = (
    *(16, 20, 25, 35, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000),
    *(1250, 1600, 2000, 2500, 3150, 4000),
)
# The answer shows so many of them, from the one before the first that is enough.
FUSES_SHOWN = 4


@dataclass(frozen=True)
class Visit:
    """Times in hours since the first day began. `kw` is the most that the car took."""

    arrives: float
    stays: float
    kwh: float
    kw: float


@dataclass(frozen=True)
class Queue:
    """Those that found a charging point, from when on, and how long each of all waited."""

    served: Sequence[Visit]
    waited: Sequence[float]
    turned_away: int


def grown(visits: Sequence[Visit], growth: float, chance: random.Random) -> list[Visit]:
    """With so much more of them: 0.5 is half as many again. The others come at about their time."""
    found = list(visits)
    for visit in visits:
        more = math.floor(growth) + (chance.random() < growth % 1)
        for _ in range(more):
            found.append(replace(visit, arrives=max(visit.arrives + chance.uniform(-1, 1), 0)))
    return sorted(found, key=lambda one: one.arrives)


def queue(visits: Sequence[Visit], points: int, patience: float) -> Queue:
    """Who comes first gets the first free charging point. `visits` are in their order."""
    free = [0.0] * points
    served, waited, turned_away = [], [], 0
    for visit in visits:
        begins = max(free[0], visit.arrives)
        if begins - visit.arrives > patience:
            turned_away += 1
            continue
        heapq.heapreplace(free, begins + visit.stays)
        served.append(replace(visit, arrives=begins))
        waited.append(begins - visit.arrives)
    return Queue(served, waited, turned_away)


def charge(visits: Sequence[Visit], limit: float = math.inf) -> tuple[float, list[float]]:
    """The most kW at once, and what each car lacks when it leaves, in kWh.

    They charge as soon as they come and share the limit equally.
    """
    lacks = [visit.kwh for visit in visits]
    begins = [math.floor(visit.arrives * SLOTS) for visit in visits]
    # The kW of a car that stays for minutes only would be a guess for the whole quarter.
    ends = [
        max(math.ceil((v.arrives + v.stays) * SLOTS), begins[i] + 1) for i, v in enumerate(visits)
    ]
    order = sorted(range(len(visits)), key=lambda i: begins[i])
    here: list[int] = []
    peak, slot, coming = 0.0, 0, 0
    while here or coming < len(order):
        if not here:
            slot = max(slot, begins[order[coming]])
        while coming < len(order) and begins[order[coming]] <= slot:
            here.append(order[coming])
            coming += 1
        here = [i for i in here if ends[i] > slot and lacks[i] > 1e-6]
        # Those that want least first, so that what they leave goes to the others.
        left, taken = limit / SLOTS, 0.0
        wants = sorted((min(visits[i].kw / SLOTS, lacks[i]), i) for i in here)
        for number, (kwh, i) in enumerate(wants):
            given = min(kwh, left / (len(wants) - number))
            left -= given
            taken += given
            lacks[i] -= given
        peak = max(peak, taken * SLOTS)
        slot += 1
    return peak, lacks


class PointsOption(BaseModel):
    points: int
    turned_away_percent: float = Field(description="Of all cars: those that wouldn't wait so long.")
    waited_percent: float = Field(description="Of all cars: those that waited and then charged.")
    mean_wait_minutes: float = Field(description="Of those that waited.")


class ConnectionOption(BaseModel):
    amps: int = Field(description="For charging alone, on each of three phases.")
    kw: float
    short_percent: float = Field(
        description="Of the cars that charged: those that would leave with less than they would "
        "without a limit."
    )
    lacked_kwh: float = Field(description="What they would lack together, in an average week.")


class GrowthPlan(BaseModel):
    days: int = Field(description="So many past days, up to yesterday, were looked at.")
    days_needed: int = Field(description="With fewer there is no plan.")
    cars: float = Field(description="In an average week of them.")
    cars_then: float = Field(description="In an average week with the growth.")
    points_now: int = Field(description="Charging points that the site has.")
    points_needed: int | None = Field(
        description="With them at most 2 % of the cars drive on. Null without a plan."
    )
    points: int | None = Field(description="With so many the connection was worked out.")
    points_options: list[PointsOption]
    peak_kw: float | None = Field(description="The most at once without a limit.")
    amps_needed: int | None = Field(
        description="The smallest fuse with which at most 2 % of the cars leave short. Null "
        "without a plan, or if even the largest isn't enough."
    )
    connections: list[ConnectionOption]


def work_out(
    visits: Sequence[Visit], days: int, now: int, growth: float, patience: float, points: int | None
) -> GrowthPlan:
    chance = random.Random(1)  # noqa: S311  # the same question gets the same answer
    draws = [grown(visits, growth, chance) for _ in range(DRAWS)]
    cars = sum(map(len, draws))

    def lost(count: int) -> float:
        return sum(queue(draw, count, patience).turned_away for draw in draws) / cars

    low, high = 1, MOST_POINTS
    while low < high:
        middle = (low + high) // 2
        low, high = (low, middle) if lost(middle) <= FEW else (middle + 1, high)
    needed = low
    options = []
    for count in sorted({now, *range(needed - 2, needed + 3)}):
        if count < 1:
            continue
        queues = [queue(draw, count, patience) for draw in draws]
        waited = [hours for one in queues for hours in one.waited if hours > 0]
        options.append(
            PointsOption(
                points=count,
                turned_away_percent=round(100 * sum(q.turned_away for q in queues) / cars, 1),
                waited_percent=round(100 * len(waited) / cars, 1),
                mean_wait_minutes=round(60 * sum(waited) / len(waited), 1) if waited else 0,
            )
        )

    chosen = points or needed
    served = [queue(draw, chosen, patience).served for draw in draws]
    free = [charge(one) for one in served]
    peak = max(kw for kw, _ in free)
    connections: list[ConnectionOption] = []
    amps_needed = None
    # From the first that is enough for everyone downwards, until too many are short.
    most = next((i for i, amps in enumerate(FUSES) if _kw(amps) >= peak), len(FUSES) - 1)
    for amps in reversed(FUSES[: most + 1]):
        lacking = []
        for one, (_, without) in zip(served, free, strict=True):
            _, lacks = charge(one, _kw(amps))
            lacking += [kwh - before for kwh, before in zip(lacks, without, strict=True)]
        short = sum(kwh > ENOUGH_KWH for kwh in lacking) / len(lacking) if lacking else 0
        connections.append(
            ConnectionOption(
                amps=amps,
                kw=round(_kw(amps), 1),
                short_percent=round(100 * short, 1),
                lacked_kwh=round(sum(lacking) / DRAWS / days * 7, 1),
            )
        )
        if short > FEW:
            break
        amps_needed = amps
    return GrowthPlan(
        days=days,
        days_needed=FEWEST_DAYS,
        cars=round(len(visits) / days * 7, 1),
        cars_then=round(cars / DRAWS / days * 7, 1),
        points_now=now,
        points_needed=needed,
        points=chosen,
        points_options=options,
        peak_kw=round(peak, 1),
        amps_needed=amps_needed,
        connections=connections[::-1][:FUSES_SHOWN],
    )


def _kw(amps: float) -> float:
    return 3 * VOLTS * amps / 1000


_VISITS = text("""
    SELECT started_at, ended_at, greatest(meter_wh - meter_start_wh, 0) / 1000 AS kwh,
        (SELECT max(power_w) FROM meter_readings
            WHERE organisation_id = :organisation AND session_id = charging_sessions.id
        ) / 1000 AS kw
    FROM charging_sessions JOIN stations ON stations.id = station_id
    WHERE charging_sessions.organisation_id = :organisation AND site_id = :site
        AND started_at >= :begin AND started_at < :end AND ended_at > started_at AND NOT abandoned
    ORDER BY started_at, charging_sessions.id
""")

_SITE = text("""
    SELECT (
        SELECT count(DISTINCT (station_id, evse)) FROM connectors JOIN stations ON id = station_id
        WHERE connectors.organisation_id = :organisation AND site_id = :site
    ) AS points, (
        SELECT started_at FROM charging_sessions JOIN stations ON stations.id = station_id
        WHERE charging_sessions.organisation_id = :organisation AND site_id = :site
        ORDER BY started_at LIMIT 1
    ) AS first
""")


async def _read(
    db: AsyncSession, organisation_id: UUID, site_id: UUID
) -> tuple[list[Visit], int, int]:
    """Who came, on how many days, and how many charging points there are."""
    asked = {"organisation": organisation_id, "site": site_id}
    site = (await db.execute(_SITE, asked)).one()
    if site.first is None:
        return [], 0, site.points
    now = datetime.now(MARKET)
    days = min((now.date() - site.first.astimezone(MARKET).date()).days, MOST_DAYS)
    begin = midnight(now, -days)
    visits = []
    for row in await db.execute(_VISITS, asked | {"begin": begin, "end": midnight(now)}):
        stays = (row.ended_at - row.started_at) / timedelta(hours=1)
        kwh = float(row.kwh or 0)
        # Without readings of its power it charged evenly, as far as anyone knows.
        kw = max(float(row.kw or 0), kwh / stays)
        visits.append(Visit((row.started_at - begin) / timedelta(hours=1), stays, kwh, kw))
    return visits, days, site.points


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Usage"])

# As for what_if.py: one at a time leaves room for everything else.
_alone = asyncio.Semaphore(1)


@router.get(
    "/sites/{site_id}/growth",
    operation_id="planGrowth",
    summary="What a site would need if more cars came",
    description="The cars of the last four weeks come once more, some of them several times. "
    "Every car can use every charging point, charges at once and stays as long as it did. Cars "
    "that found no free charging point in the past are unknown, so for a site that is full today "
    "this is rather too little. The same question gets the same answer.",
    responses=problems(401, 404, 422),
)
async def plan_growth(
    tenant: InOrganisation,
    site_id: UUID,
    growth: Annotated[int, Query(ge=0, le=400, description="More cars, in percent.")] = 50,
    patience: Annotated[
        int, Query(ge=0, le=240, description="So many minutes a car waits for a free one.")
    ] = 15,
    points: Annotated[
        int | None,
        Query(ge=1, le=MOST_POINTS, description="Charging points to work out the connection for."),
    ] = None,
) -> GrowthPlan:
    async with tenant.as_anyone() as db:
        await find_site(db, tenant.id, site_id)
        visits, days, now = await _read(db, tenant.id, site_id)
    if days < FEWEST_DAYS or not visits:
        return GrowthPlan(
            days=days,
            days_needed=FEWEST_DAYS,
            cars=0,
            cars_then=0,
            points_now=now,
            points_needed=None,
            points=None,
            points_options=[],
            peak_kw=None,
            amps_needed=None,
            connections=[],
        )
    async with _alone:
        return await asyncio.to_thread(
            work_out, visits, days, now, growth / 100, patience / 60, points
        )
