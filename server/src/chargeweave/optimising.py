"""When each car at a site should charge, so that it costs little and everyone leaves with enough.

A plain function like in sharing.py, which has the last word: this only says how much of its share a
car should use now. It is worked out again whenever something changes, so only the first part of a
plan is ever used. The rest shows that everything still fits.
"""

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import highspy

from chargeweave.sharing import LEAST, Circuit, Load, Phase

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
    been `sold` for. A battery that gives power has amps below zero. It never feeds the grid.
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
    for id, stay in stays.items():
        columns[id] = []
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
    gives: dict[Id, list[int]] = {}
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
        elif not batteries:
            continue
        # The roof and the batteries give no more than is taken.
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
            amps - max(values[column], 0.0) for amps, column in zip(plans[id], found, strict=True)
        ]
    return plans


def _nothing_or_enough(
    solver: highspy.Highs, stay: Stay, amps: int, spare: int, most_spare: float
) -> None:
    """No car charges with less than the least. Only what counts now has to be exact."""
    going_on = -STOPPING if stay.charging else 0
    solver.addCol(going_on, 0, 1 if stay.most >= LEAST else 0, 0, [], [])
    charges = int(solver.getNumCol()) - 1
    solver.changeColIntegrality(charges, highspy.HighsVarType.kInteger)
    solver.addRow(0, highspy.kHighsInf, 2, [amps, charges], [1.0, -float(LEAST)])
    solver.addRow(-highspy.kHighsInf, 0, 2, [amps, charges], [1.0, -float(stay.most)])
    solver.addRow(-highspy.kHighsInf, 0, 2, [spare, charges], [1.0, -most_spare])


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
    gets = sum(one * min(max(stay.hours - n / 4, 0), 0.25) for n, one in enumerate(amps)) * kwh
    return stay.kwh - gets > LITTLE or (before and stay.kwh > LEAST * kwh * stay.hours)
