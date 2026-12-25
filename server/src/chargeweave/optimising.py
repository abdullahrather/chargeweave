"""When each car at a site should charge, so that it costs little and everyone leaves with enough.

A plain function like in sharing.py, which has the last word: this only says how much of its share a
car should use now. It is worked out again whenever something changes, so only the first part of a
plan is ever used. The rest shows that everything still fits.
"""

from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import zip_longest
from types import MappingProxyType
from typing import Any

import highspy

from chargeweave.sharing import LEAST, Circuit, Load, Phase
from chargeweave.timetables import LOSSES

VOLTS = 230
ALL_PHASES: frozenset[Phase] = frozenset({"L1", "L2", "L3"})
# What a missing kWh counts, in the currency of the prices. Far more than one can ever cost.
MISSING = 100.0
# What waiting an hour with a kWh has to save. Drivers also leave earlier than they said.
SOONER = 0.0001
# What stopping a car has to save, in the same currency. Else cars that cost the same would take
# turns all the time, and no car likes to be switched on and off.
STOPPING = 0.01
# The share that gets through when a battery is charged, and again when it gives power.
THROUGH = 0.95
# What a kWh from a battery costs it in years of life.
WEAR = 0.04
# Less than this many kWh is no reason to worry anybody.
LITTLE = 1.0
# Seconds. A site is planned again every few minutes, so a good plan now beats the best one later.
TIME_LIMIT = 5.0


@dataclass(frozen=True)
class Store:
    """The battery of a car that may give something back while it stays. In kWh inside of it."""

    # The most amps that the car gives on each phase.
    most: int
    inside: float
    # It never gives so much that less than this is left.
    least: float
    # What has to be in it when it leaves.
    leaves_with: float


@dataclass(frozen=True)
class Stay:
    """A car, and what its driver wants."""

    circuit: Hashable
    phases: frozenset[Phase]
    # The most amps that it, its cable or its charging point can take from each phase.
    most: int
    # What it still needs, by the station's meter.
    kwh: float
    # Hours until it leaves.
    hours: float
    charging: bool = False
    store: Store | None = None


@dataclass(frozen=True)
class Battery:
    """One that stays at the site, on all three phases."""

    circuit: Hashable
    # The most amps that it takes from each phase, or gives.
    most: float
    kwh: float
    # How much of that is in it.
    charged: float


def optimise[Id: Hashable](
    circuits: Mapping[Any, Circuit],
    others: Sequence[Iterable[Load]],
    stays: Mapping[Id, Stay],
    prices: Sequence[float],
    slot: float = 0.25,
    own: Sequence[float] = (),
    sold: float = 0,
    batteries: Mapping[Id, Battery] = MappingProxyType({}),
) -> dict[Id, list[float]]:
    """The amps per phase for each car and battery in each slot of so many hours, from now on.

    `prices` are for a kWh in each slot, and `others` what else hangs on the circuits then. Later
    than the last price nothing is planned. `own` are the kWh of solar power that are left over in
    each slot, or below zero what everything else has to buy. Solar power costs what it would have
    been `sold` for. A battery or car that gives power has amps below zero. None feeds the grid.
    """
    if not stays and not batteries:
        return {}
    solver = highspy.Highs()  # type: ignore[no-untyped-call]
    solver.setOptionValue("output_flag", False)
    solver.setOptionValue("time_limit", TIME_LIMIT)
    endless = highspy.kHighsInf

    def variable(cost: float, most: float) -> int:
        solver.addCol(cost, 0, most, 0, [], [])
        return int(solver.getNumCol()) - 1

    columns: dict[Id, list[int]] = {}
    # What each phase of each circuit carries in each slot.
    carries: defaultdict[tuple[Hashable, Phase, int], list[int]] = defaultdict(list)
    # The kWh that cars take in each slot, by column.
    takes: list[dict[int, float]] = [{} for _ in prices]
    gives: dict[Id, list[int]] = {}
    for id, stay in stays.items():
        columns[id] = []
        if stay.store:
            gives[id] = []
            _plan_store(
                solver, variable, stay, stay.store, prices, slot, columns[id], gives[id], takes
            )
            for number, column in enumerate(columns[id]):
                for place in _places(circuits, stay):
                    carries[*place, number].append(column)
            continue
        kwh = []
        for number, price in enumerate(prices):
            # The share of the slot in which it is still there.
            there = min(max(stay.hours / slot - number, 0), 1)
            if there == 0:
                break
            kwh.append(VOLTS * len(stay.phases) / 1000 * slot * there)
            column = variable((price + SOONER * number * slot) * kwh[-1], stay.most)
            columns[id].append(column)
            takes[number][column] = kwh[-1]
            for place in _places(circuits, stay):
                carries[*place, number].append(column)
        missing = variable(MISSING, endless)
        row = {**dict(zip(columns[id], kwh, strict=True)), missing: 1.0}
        if columns[id]:
            # The least may be more than it still needs now. It stops when it has enough, so what it
            # doesn't take isn't paid for either.
            most_spare = max(LEAST * kwh[0] - stay.kwh, 0)
            spare = variable(SOONER - prices[0], most_spare)
            row[spare] = takes[0][spare] = -1.0
            _nothing_or_enough(solver, stay, columns[id][0], spare, most_spare)
        solver.addRow(stay.kwh, stay.kwh, len(row), list(row), list(row.values()))

    amp = 3 * VOLTS / 1000 * slot
    for id, battery in batteries.items():
        columns[id], gives[id] = [], []
        # What is still in it at the end is worth what electricity usually costs.
        worth = max(sum(prices) / len(prices) * THROUGH - WEAR, 0) if prices else 0
        before: int | None = None
        for number, price in enumerate(prices):
            charge = variable((price + SOONER * number * slot) * amp, battery.most)
            give = variable((WEAR - price) * amp, battery.most)
            inside = variable(-worth if number == len(prices) - 1 else 0, battery.kwh)
            columns[id].append(charge)
            gives[id].append(give)
            for place in _places(circuits, Load(battery.circuit, ALL_PHASES, 0)):
                carries[*place, number].append(charge)
            takes[number] |= {charge: amp, give: -amp}
            row = {inside: 1.0, charge: -amp * THROUGH, give: amp / THROUGH}
            if before is not None:
                row[before] = -1.0
            start = min(battery.charged, battery.kwh) if before is None else 0.0
            solver.addRow(start, start, len(row), list(row), list(row.values()))
            # Not both at once.
            solver.addRow(-endless, battery.most, 2, [charge, give], [1.0, 1.0])
            before = inside

    for number, (price, taking) in enumerate(zip(prices, takes, strict=True)):
        left = own[number] if number < len(own) else 0.0
        row = {column: -kwh for column, kwh in taking.items()}
        if left > 0 and price > sold and taking:
            row[variable(sold - price, left)] = 1.0
        elif not gives:
            continue
        # The roof, the batteries and the cars give no more than is taken.
        solver.addRow(-endless, max(-left, 0), len(row), list(row), list(row.values()))

    taken: defaultdict[tuple[Hashable, Phase, int], int] = defaultdict(int)
    for number, loads in enumerate(others):
        for load in loads:
            for place in _places(circuits, load):
                taken[*place, number] += load.amps
    for (circuit, phase, number), found in carries.items():
        room = max(circuits[circuit].amps - taken[circuit, phase, number], 0)
        solver.addRow(-endless, room, len(found), found, [1.0] * len(found))

    solver.run()
    values = solver.getSolution().col_value
    if not values:
        raise ArithmeticError(f"no plan: {solver.getModelStatus()}")
    plans = {
        id: [max(values[column], 0.0) for column in found] + [0.0] * (len(prices) - len(found))
        for id, found in columns.items()
    }
    for id, found in gives.items():
        plans[id] = [
            amps - (max(values[column], 0.0) if column is not None else 0.0)
            for amps, column in zip_longest(plans[id], found)
        ]
    return plans


def _plan_store(
    solver: highspy.Highs,
    variable: Callable[[float, float], int],
    stay: Stay,
    store: Store,
    prices: Sequence[float],
    slot: float,
    columns: list[int],
    gives: list[int],
    takes: list[dict[int, float]],
) -> None:
    """Like a battery at the site, but it leaves, and then it has to have enough."""
    # It isn't charged fuller than it has to be, only to give that back.
    full = max(store.leaves_with, store.inside)
    least = min(store.least, store.inside)
    # What it has more than it needs saves charging it another day.
    worth = max(sum(prices) / len(prices) * LOSSES, 0) if prices else 0
    before: int | None = None
    for number, price in enumerate(prices):
        there = min(max(stay.hours / slot - number, 0), 1)
        if there == 0:
            break
        kwh = VOLTS * len(stay.phases) / 1000 * slot * there
        charge = variable((price + SOONER * number * slot) * kwh, stay.most)
        # What makes no difference isn't worth moving.
        give = variable((WEAR + SOONER - price) * kwh, store.most)
        inside = variable(0, full)
        solver.changeColBounds(inside, least, full)
        columns.append(charge)
        gives.append(give)
        takes[number] |= {charge: kwh, give: -kwh}
        row = {inside: 1.0, charge: -kwh / LOSSES, give: kwh * LOSSES}
        if number == 0:
            most_spare = max(LEAST * kwh - (full - store.inside) * LOSSES, 0)
            spare = variable(SOONER - price, most_spare)
            row[spare] = 1 / LOSSES
            takes[0][spare] = -1.0
            charges = _nothing_or_enough(solver, stay, charge, spare, most_spare)
            returns = _all_or_nothing(solver, give, store.most)
            solver.addRow(-highspy.kHighsInf, 1, 2, [charges, returns], [1.0, 1.0])
        elif stay.most and store.most:
            # Not both at once.
            shares = [1 / stay.most, 1 / store.most]
            solver.addRow(-highspy.kHighsInf, 1, 2, [charge, give], shares)
        if before is not None:
            row[before] = -1.0
        start = store.inside if before is None else 0.0
        solver.addRow(start, start, len(row), list(row), list(row.values()))
        before = inside
    if before is not None:
        missing = variable(MISSING * LOSSES, highspy.kHighsInf)
        more = variable(-worth, highspy.kHighsInf)
        level = [before, missing, more], [1.0, 1.0, -1.0]
        solver.addRow(store.leaves_with, store.leaves_with, 3, *level)


def _all_or_nothing(solver: highspy.Highs, amps: int, most: int) -> int:
    """Between nothing and the least there is nothing. Returns the column that says which."""
    solver.addCol(0, 0, 1 if most >= LEAST else 0, 0, [], [])
    does = int(solver.getNumCol()) - 1
    solver.changeColIntegrality(does, highspy.HighsVarType.kInteger)
    solver.addRow(0, highspy.kHighsInf, 2, [amps, does], [1.0, -float(LEAST)])
    solver.addRow(-highspy.kHighsInf, 0, 2, [amps, does], [1.0, -float(most)])
    return does


def _nothing_or_enough(
    solver: highspy.Highs, stay: Stay, amps: int, spare: int, most_spare: float
) -> int:
    """No car charges with less than the least. Only what counts now has to be exact."""
    charges = _all_or_nothing(solver, amps, stay.most)
    if stay.charging:
        solver.changeColCost(charges, -STOPPING)
    solver.addRow(-highspy.kHighsInf, 0, 2, [spare, charges], [1.0, -most_spare])
    return charges


def _places(circuits: Mapping[Any, Circuit], what: Stay | Load) -> list[tuple[Hashable, Phase]]:
    places: list[tuple[Hashable, Phase]] = []
    circuit: Hashable | None = what.circuit
    while circuit is not None:
        # In the same order every time, or equally good plans would be picked by chance.
        places += [(circuit, phase) for phase in sorted(what.phases)]
        circuit = circuits[circuit].parent
    return places


def comes_first(stay: Stay, amps: Sequence[float], *, before: bool) -> bool:
    """Whether the car would leave without enough, with these amps in each quarter of an hour.

    Then it stays first until the least that a car charges with is enough. Otherwise it would lose
    its place as soon as that has helped, and get it back a little later.
    """
    kwh = VOLTS * len(stay.phases) / 1000
    each = [one * min(max(stay.hours - n / 4, 0), 0.25) * kwh for n, one in enumerate(amps)]
    gets = sum(each)
    if stay.store:
        level = stay.store.inside + sum(one / LOSSES if one > 0 else one * LOSSES for one in each)
        # As much as is missing in it is missing at the meter, and a little more.
        gets = stay.kwh - (stay.store.leaves_with - level) * LOSSES
    return stay.kwh - gets > LITTLE or (before and stay.kwh > LEAST * kwh * stay.hours)
