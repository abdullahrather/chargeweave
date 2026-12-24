"""What a past day at a site would have cost if its cars had charged differently.

The cars are those that came that day. They leave when they left and want what they got, from the
charging points where they were. Everything goes in steps of a quarter of an hour, like the prices.
"""

import asyncio
import math
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.batteries import WATTS, batteries_at
from chargeweave.building import PHASES, own_phases
from chargeweave.inventory import find_site
from chargeweave.models import (
    BuildingQuarter,
    ChargingSession,
    Circuit,
    ExchangePrice,
    MeterReading,
    PowerReason,
    Site,
    Station,
)
from chargeweave.optimising import (
    ALL_PHASES,
    THROUGH,
    VOLTS,
    WEAR,
    Battery,
    Stay,
    optimise,
)
from chargeweave.prices import MARKET, QUARTER, midnight
from chargeweave.problems import Problem, problems
from chargeweave.sharing import LEAST, Car, Load, Phase, share
from chargeweave.sharing import Circuit as Fuse
from chargeweave.tenancy import InOrganisation
from chargeweave.waiting import BUILDING, RESERVE

# What buildings took is kept for ten days, and cars may stay after midnight.
DAYS_BACK = 8
# Nobody is followed for longer than this after the day began.
MOST_QUARTERS = 2 * 96
# A car lacks something if it is more than this.
ENOUGH_KWH = 0.5
HOURS = QUARTER / timedelta(hours=1)

type Way = Literal["was", "at_once", "planned"]


@dataclass(frozen=True)
class Visit:
    """A car. Times are in quarters of an hour since the day began."""

    circuit: Hashable
    phases: frozenset[Phase]
    # The most amps that it took from each phase.
    most: int
    arrives: float
    leaves: float
    kwh: float


@dataclass(frozen=True)
class Day:
    circuits: Mapping[Hashable, Fuse]
    # For each quarter: what the buildings take, and the kWh of all of them, below zero when more
    # comes from the roof.
    buildings: Sequence[Sequence[Load]]
    net: Sequence[float]
    # In euros for a kWh.
    prices: Sequence[float]
    sold: float
    visits: Mapping[UUID, Visit]
    batteries: Mapping[UUID, Battery] = field(default_factory=dict)


@dataclass
class Outcome:
    euros: float = 0
    kwh: float = 0
    # Cars that would have left with less than they got, and what they would lack together.
    short: int = 0
    lacked: float = 0
    # What the battery gave.
    battery_kwh: float = 0


def bill(day: Day, taken: Sequence[float], stored: Sequence[float] = ()) -> float:
    """What cars and battery add to what the site pays, when they take so many kWh."""
    euros = 0.0
    for number, kwh in enumerate(taken):
        price, before = day.prices[number], day.net[number]
        after = before + kwh + (stored[number] if stored else 0)
        euros += _pay(after, price, day.sold) - _pay(before, price, day.sold)
    return euros


def _pay(kwh: float, price: float, sold: float) -> float:
    return kwh * (price if kwh > 0 else sold)


def replay(day: Day, *, planned: bool) -> Outcome:
    """The day once more, with everyone charging at once or by the optimiser's plan.

    The plan knows the prices, the buildings and when those who are there will leave, but not who
    is still to come. As always it wants them to be ready some time before.
    """
    slots = len(day.prices)
    needs = {id: visit.kwh for id, visit in day.visits.items()}
    turned = {id: visit.arrives for id, visit in day.visits.items()}
    charging: set[UUID] = set()
    inside = {id: battery.charged for id, battery in day.batteries.items()} if planned else {}
    taken, stored = [0.0] * slots, [0.0] * slots
    outcome = Outcome()
    for now in range(slots):
        # Who comes within a quarter begins with the next one, and stays as much longer.
        here = {
            id: visit
            for id, visit in day.visits.items()
            if math.ceil(visit.arrives) <= now < _leaves(visit) and needs[id] > 0
        }
        if not here and not inside:
            continue
        most = {id: float(visit.most) for id, visit in here.items()}
        if planned:
            plan = optimise(
                day.circuits,
                day.buildings[now:],
                {
                    id: Stay(
                        visit.circuit,
                        visit.phases,
                        visit.most,
                        needs[id],
                        max(_leaves(visit) - RESERVE / QUARTER - now, 1) * HOURS,
                        id in charging,
                    )
                    for id, visit in here.items()
                },
                day.prices[now:],
                own=[-kwh for kwh in day.net[now:]],
                sold=day.sold,
                batteries={
                    id: replace(battery, charged=inside[id])
                    for id, battery in day.batteries.items()
                },
            )
            most = {id: amps[0] for id, amps in plan.items()}
        cars = {
            id: Car(
                visit.circuit,
                visit.phases,
                round(most[id]),
                (now - turned[id]) * QUARTER.total_seconds(),
                id in charging,
            )
            for id, visit in here.items()
        }
        given = share(day.circuits, day.buildings[now], cars)
        for id, amps in given.items():
            if (amps >= LEAST) != (id in charging):
                turned[id] = now
                charging ^= {id}
            part = min(_leaves(here[id]) - now, 1)
            kwh = min(amps * _kwh(here[id].phases) * part, needs[id])
            needs[id] -= kwh
            taken[now] += kwh
        for id in inside:
            kwh = most[id] * WATTS / 1000 * HOURS
            if kwh > 0:
                kwh = min(kwh, (day.batteries[id].kwh - inside[id]) / THROUGH)
                inside[id] += kwh * THROUGH
            else:
                # It never feeds the grid.
                needed = max(day.net[now] + taken[now] + stored[now], 0)
                kwh = -min(-kwh, inside[id] * THROUGH, needed)
                inside[id] += kwh / THROUGH
                outcome.battery_kwh -= kwh
            stored[now] += kwh
    lacking = [kwh for kwh in needs.values() if kwh > ENOUGH_KWH]
    outcome.short, outcome.lacked = len(lacking), sum(lacking)
    outcome.kwh = sum(taken)
    outcome.euros = bill(day, taken, stored) + outcome.battery_kwh * WEAR
    # What is left in the battery is worth what electricity cost on average, as for the optimiser.
    worth = max(sum(day.prices) / slots * THROUGH - WEAR, 0)
    outcome.euros -= sum(inside.values()) * worth
    return outcome


def _leaves(visit: Visit) -> float:
    return visit.leaves + math.ceil(visit.arrives) - visit.arrives


def _kwh(phases: Iterable[Phase]) -> float:
    """What one amp on each of these phases brings in a quarter of an hour."""
    return VOLTS * len(list(phases)) / 1000 * HOURS


def spread(readings: Sequence[tuple[float, float]], slots: int) -> list[float]:
    """The kWh in each quarter, from what the meter said at some moments."""
    found = [0.0] * slots
    for (since, before), (until, after) in pairwise(readings):
        for number in range(max(math.floor(since), 0), min(math.ceil(until), slots)):
            part = min(until, number + 1) - max(since, number)
            if until > since and part > 0:
                found[number] += (after - before) * part / (until - since)
    return found


class WhatIfResult(BaseModel):
    way: Way = Field(
        description="`was`: as they really charged. `at_once`: everyone from the moment they came,"
        " with equal shares. `planned`: by the optimiser, as if it had known when each car leaves."
    )
    euros: float = Field(description="What the cars, and the battery, added to what is paid.")
    kwh: float = Field(description="What the cars got.")
    short: int = Field(description="Cars that would have got less than they really did.")
    lacked_kwh: float = Field(description="And what they would lack together.")
    battery_kwh: float = Field(description="What the battery gave.")


class WhatIf(BaseModel):
    day: date
    cars: int = Field(description="How many came that day and have left since.")
    left_out: int = Field(
        description="Those that nobody can say enough about: still there, without an end or without"
        " readings, or at a station that isn't on a circuit."
    )
    results: list[WhatIfResult] = Field(description="Empty without cars.")


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Circuits"])

# Working out a day takes a while. One at a time leaves room for everything else.
_alone = asyncio.Semaphore(1)


@router.get(
    "/sites/{site_id}/what-if",
    operation_id="whatIf",
    summary="What a past day would have cost if the cars had charged differently",
    description="With exchange prices and what the site pays on top. Cars that come within a"
    " quarter of an hour begin with the next one, and take as much as they took at most. What a"
    " battery gave costs 4 ct for each kWh, for its wear. `was` doesn't count the battery. Circuits"
    " and prices on top count as they are today.",
    responses=problems(401, 404, 409, 422),
)
async def what_if(
    tenant: InOrganisation,
    site_id: UUID,
    day: Annotated[date, Query(description="One of the last eight, by the German calendar.")],
    amps: Annotated[
        int | None,
        Query(ge=6, le=10_000, description="Another size for the circuits nothing else feeds."),
    ] = None,
    battery_kwh: Annotated[
        int | None, Query(ge=0, le=100_000, description="Another battery, or none with 0.")
    ] = None,
    battery_kw: Annotated[int, Query(ge=1, le=4_000)] = 50,
) -> WhatIf:
    today = datetime.now(MARKET).date()
    if not timedelta() < today - day <= timedelta(days=DAYS_BACK):
        raise Problem(422, "invalid", "Only the last eight days can be looked at.")
    async with tenant.may("business.see") as db:
        await find_site(db, tenant.id, site_id)
        found, was, left_out = await _read(db, tenant.id, site_id, day)
    if amps is not None:
        fuses = {
            id: fuse if fuse.parent else replace(fuse, amps=amps)
            for id, fuse in found.circuits.items()
        }
        found = replace(found, circuits=fuses)
    if battery_kwh is not None:
        first = next((id for id, fuse in found.circuits.items() if fuse.parent is None), None)
        one = Battery(first, battery_kw * 1000 / WATTS, battery_kwh, 0)
        found = replace(found, batteries={UUID(int=0): one} if battery_kwh and first else {})
    if not found.visits:
        return WhatIf(day=day, cars=0, left_out=left_out, results=[])
    async with _alone:
        at_once = await asyncio.to_thread(replay, found, planned=False)
        planned = await asyncio.to_thread(replay, found, planned=True)
    outcomes: dict[Way, Outcome] = {"was": was, "at_once": at_once, "planned": planned}
    return WhatIf(
        day=day,
        cars=len(found.visits),
        left_out=left_out,
        results=[
            WhatIfResult(
                way=way,
                euros=round(one.euros, 2),
                kwh=round(one.kwh, 1),
                short=one.short,
                lacked_kwh=round(one.lacked, 1),
                battery_kwh=round(one.battery_kwh, 1),
            )
            for way, one in outcomes.items()
        ],
    )


async def _read(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, day: date
) -> tuple[Day, Outcome, int]:
    """The day as it was, what it cost, and how many cars are left out."""
    begins = midnight(datetime(day.year, day.month, day.day, 12, tzinfo=MARKET))
    ends = midnight(begins, 1)
    site = (await db.scalars(select(Site).where(Site.id == site_id))).one()
    circuits = (
        await db.scalars(
            select(Circuit)
            .where(Circuit.organisation_id == organisation_id, Circuit.site_id == site_id)
            .order_by(Circuit.id)
        )
    ).all()
    rows = (
        await db.execute(
            select(ChargingSession, Station)
            .join(Station, Station.id == ChargingSession.station_id)
            .where(
                ChargingSession.organisation_id == organisation_id,
                Station.site_id == site_id,
                ChargingSession.started_at >= begins,
                ChargingSession.started_at < ends,
            )
            .order_by(ChargingSession.id)
        )
    ).all()

    def slot(at: datetime) -> float:
        return (at - begins) / QUARTER

    sessions = [session.id for session, _ in rows]
    readings: dict[UUID, list[tuple[float, float]]] = {id: [] for id in sessions}
    power: dict[UUID, float] = {}
    meter = await db.execute(
        select(
            MeterReading.session_id, MeterReading.at, MeterReading.energy_wh, MeterReading.power_w
        )
        .where(MeterReading.session_id.in_(sessions))
        .order_by(MeterReading.session_id, MeterReading.at)
    )
    for id, at, energy_wh, power_w in meter:
        if energy_wh is not None:
            readings[id].append((slot(at), float(energy_wh) / 1000))
        power[id] = max(power.get(id, 0), float(power_w or 0))

    # How many phases each car used in the end, as balancing.py saw it.
    seen = await db.execute(
        select(PowerReason.session_id, PowerReason.phases)
        .where(PowerReason.session_id.in_(sessions))
        .order_by(PowerReason.at)
    )
    used: dict[UUID, int] = {id: phases for id, phases in seen}

    visits, taken = {}, [0.0] * MOST_QUARTERS
    for session, station in rows:
        curve = readings[session.id]
        if (
            session.ended_at is None
            or session.abandoned
            or station.circuit_id is None
            or len(curve) < 2
            or slot(session.ended_at) > MOST_QUARTERS
        ):
            continue
        phases = own_phases(station)[: used.get(session.id, 3)]
        kwh = curve[-1][1] - curve[0][1]
        stays = slot(session.ended_at) - slot(session.started_at)
        if kwh <= 0 or stays <= 0:
            continue
        watts = max(power[session.id], kwh / stays / HOURS * 1000)
        most = math.ceil(watts / VOLTS / len(phases))
        visits[session.id] = Visit(
            station.circuit_id,
            frozenset(phases),
            max(min(most, station.amps or most), LEAST),
            slot(session.started_at),
            slot(session.ended_at),
            kwh,
        )
        taken = [a + b for a, b in zip(taken, spread(curve, MOST_QUARTERS), strict=True)]

    batteries = {
        one.circuit_id: Battery(one.circuit_id, one.kw * 1000 / WATTS, one.kwh, 0)
        for one in await batteries_at(db, organisation_id, site_id)
    }
    # A whole day, because a battery also works when no car is there.
    last = max((_leaves(visit) for visit in visits.values()), default=0)
    slots = min(max(math.ceil(last), 96), MOST_QUARTERS) if visits else 0
    loads, net = await _buildings(db, circuits, begins, slots)
    found = Day(
        {c.id: Fuse(c.amps, c.parent_id) for c in circuits},
        loads,
        net,
        await _prices(db, begins, slots, float(site.on_top) / 100),
        float(site.fed_in) / 100,
        visits,
        batteries,
    )
    was = Outcome(bill(found, taken[:slots]), sum(taken))
    return found, was, len(rows) - len(visits)


async def _buildings(
    db: AsyncSession, circuits: Iterable[Circuit], begins: datetime, slots: int
) -> tuple[list[list[Load]], list[float]]:
    """What the buildings took. Where nobody measured, it is the share that waiting.py expects."""
    most = {circuit.id: circuit.building_amps for circuit in circuits if circuit.building_amps}
    past = BuildingQuarter
    known = {
        (one.circuit_id, round((one.starts_at - begins) / QUARTER)): float(one.amps) / one.readings
        for one in await db.scalars(
            select(past).where(
                past.circuit_id.in_(most),
                past.starts_at >= begins,
                past.starts_at < begins + slots * QUARTER,
            )
        )
    }
    loads, net = [], []
    for number in range(slots):
        # On all phases together. How they shared it isn't kept, so it counts as evenly.
        amps = {id: known.get((id, number), 3 * BUILDING * a) for id, a in most.items()}
        loads.append(
            [
                Load(id, ALL_PHASES, math.ceil(max(all_of_it, 0) / 3))
                for id, all_of_it in amps.items()
            ]
        )
        net.append(sum(amps.values()) * _kwh(PHASES[:1]))
    return loads, net


async def _prices(db: AsyncSession, begins: datetime, slots: int, on_top: float) -> list[float]:
    price = ExchangePrice
    rows = await db.execute(
        select(price.starts_at, price.euros_per_mwh).where(
            price.starts_at >= begins, price.starts_at < begins + slots * QUARTER
        )
    )
    known = {at.astimezone(UTC): float(euros) / 1000 + on_top for at, euros in rows}
    times = [begins + number * QUARTER for number in range(slots)]
    if any(at not in known for at in times):
        raise Problem(409, "no_prices", "The prices of that day aren't known.")
    return [known[at] for at in times]
