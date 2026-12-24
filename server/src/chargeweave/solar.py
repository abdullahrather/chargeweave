"""The solar power that a site has left over, now and in the hours to come.

It needs no meter of its own. The one of the building goes below zero when the roof gives more than
the building takes, and at the same time of the next days it is expected to be about the same.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.building import RECENT
from chargeweave.models import BuildingQuarter, BuildingReading, Circuit
from chargeweave.optimising import VOLTS
from chargeweave.prices import QUARTER, quarter
from chargeweave.sharing import Load

DAY = timedelta(days=1)
# The expected is the mean of so many days.
DAYS = 7
# One amp on one phase for a quarter of an hour.
KWH = VOLTS / 1000 / 4


async def left_over(
    db: AsyncSession,
    circuits: Iterable[Circuit],
    others: Iterable[Load],
    now: datetime,
    slots: int,
    unmeasured: float,
) -> list[float]:
    """The kWh in each quarter of an hour from now on, when `others` take what they take now too.
    Below zero is what the site has to buy for all that.

    A building of which nothing is known at some time takes the share `unmeasured` of its most.
    """
    most = {c.id: 3 * unmeasured * c.building_amps for c in circuits if c.building_amps}
    if not most:
        return []
    reading, past = BuildingReading, BuildingQuarter
    amps = reading.amps[1] + reading.amps[2] + reading.amps[3]
    rows = await db.execute(
        select(reading.circuit_id, func.avg(amps))
        .where(reading.circuit_id.in_(most), reading.at > now - RECENT)
        .group_by(reading.circuit_id)
    )
    lately = {id: float(mean) for id, mean in rows}
    known: defaultdict[UUID, dict[datetime, float]] = defaultdict(dict)
    for one in await db.scalars(
        select(past).where(
            past.circuit_id.in_(most),
            past.starts_at < quarter(now),
            past.starts_at >= quarter(now) - DAYS * DAY,
        )
    ):
        known[one.circuit_id][one.starts_at.astimezone(UTC)] = float(one.amps) / one.readings
    cars = sum(load.amps * len(load.phases) for load in others)

    def taken(id: UUID, slot: int) -> float:
        if slot == 0:
            return lately.get(id, most[id])
        expected = usual(known[id], quarter(now) + slot * QUARTER, now)
        return most[id] if expected is None else expected

    return [(-cars - sum(taken(id, slot) for id in most)) * KWH for slot in range(slots)]


def usual(known: Mapping[datetime, float], at: datetime, now: datetime) -> float | None:
    """The mean at the same time of the last days, or none if nothing is known of then."""
    while at >= quarter(now):
        at -= DAY
    found = [known[at - day * DAY] for day in range(DAYS) if at - day * DAY in known]
    return sum(found) / len(found) if found else None
