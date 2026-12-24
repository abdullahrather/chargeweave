"""What else takes power from a circuit: the building, its lifts, its kitchen.

A meter there reports it over the API, and the cars get what is left. When it stops reporting, the
building counts with the most it can take.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import BuildingReading, Circuit, Station
from chargeweave.sharing import Load, Phase

# The building counts with the highest reading of this time. It is also how long a reading is good.
RECENT = timedelta(minutes=2)
# Kept free for what it may take more before the next reading.
RESERVE = 1
KEPT = timedelta(days=1)

PHASES: tuple[Phase, ...] = ("L1", "L2", "L3")


def own_phases(station: Station) -> list[Phase]:
    """The circuit's phases that the station's own L1, L2 and L3 are on."""
    wiring = station.phases or ""
    return sorted((phase for phase in PHASES if phase in wiring), key=wiring.index)


@dataclass(frozen=True)
class Building:
    """What the buildings at a site take, for planning.py."""

    now: list[Load]
    # With all they can take, for when nobody measures.
    at_most: list[Load]


async def buildings(db: AsyncSession, circuits: Iterable[Circuit]) -> Building:
    known = {circuit.id: circuit.building_amps for circuit in circuits if circuit.building_amps}
    counted = await highest_lately(db, known)
    now, at_most = [], []
    for id, most in known.items():
        for number, phase in enumerate(PHASES):
            measured = counted[id][number] if id in counted else most
            now.append(Load(id, frozenset({phase}), measured))
            # Who measures more than was entered is right.
            at_most.append(Load(id, frozenset({phase}), max(measured, most)))
    return Building(now, at_most)


async def highest_lately(db: AsyncSession, circuits: Iterable[UUID]) -> dict[UUID, list[int]]:
    """What each building counts with on L1, L2 and L3, if it was measured lately."""
    if not (circuits := list(circuits)):
        return {}
    reading = BuildingReading
    found = await db.execute(
        select(reading.circuit_id, *(func.max(reading.amps[n]) for n in (1, 2, 3)))
        .where(reading.circuit_id.in_(circuits), reading.at > func.now() - RECENT)
        .group_by(reading.circuit_id)
    )
    return {id: [counts_as(amps) for amps in phases] for id, *phases in found}


def counts_as(amps: float) -> int:
    # Solar power that is left over may be gone behind the next cloud.
    return max(math.ceil(amps), 0) + RESERVE


class Measured(BaseModel):
    at: datetime
    amps: list[float] = Field(description="From L1, L2 and L3.")


async def last_measured(db: AsyncSession, circuits: Iterable[UUID]) -> dict[UUID, Measured]:
    reading = BuildingReading
    found = await db.scalars(
        select(reading)
        .where(reading.circuit_id.in_(list(circuits)))
        .ext(distinct_on(reading.circuit_id))
        .order_by(reading.circuit_id, reading.at.desc())
    )
    return {one.circuit_id: Measured(at=one.at, amps=[float(a) for a in one.amps]) for one in found}
