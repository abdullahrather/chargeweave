"""How a site's power is shared among the cars that want it.

Plain functions: no database, no clock, no messages. Everything is in whole amps per phase, because
that is what trips a fuse.
"""

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

type Phase = Literal["L1", "L2", "L3"]

# A car takes at least this much or nothing at all (IEC 61851).
LEAST = 6

# A car that got its turn keeps it for this many seconds, even while others wait.
TURN = 15 * 60


@dataclass(frozen=True)
class Circuit:
    amps: int
    # The circuit that feeds it.
    parent: Hashable | None = None


@dataclass(frozen=True)
class Load:
    """What something takes from each of these phases of a circuit, and of all circuits above."""

    circuit: Hashable
    phases: frozenset[Phase]
    amps: int


@dataclass(frozen=True)
class Car:
    circuit: Hashable
    phases: frozenset[Phase]
    # The most that it, its cable or its charging point can take.
    most: int
    # Seconds since it last started or stopped charging.
    since: float
    charging: bool = False
    # Cars with a higher number come first.
    priority: int = 0


def share[Id: Hashable](
    circuits: Mapping[Any, Circuit],
    others: Iterable[Load],
    cars: Mapping[Id, Car],
) -> dict[Id, int]:
    """The amps per phase that each car may take, so that no circuit carries too much.

    Whatever else hangs on the circuits comes first. As many cars as possible then get the least
    that a car can charge with. The rest is shared equally, among those with the highest priority
    first. If not all cars can charge at once, those with the same priority take turns.
    """
    room = _Room(circuits, others)
    # What is left for a car that isn't charging yet. Cars before it that wait hold their place, or
    # one that needs all phases would wait for ever while others get each phase that becomes free.
    # Cars that are charging go on until the one that waits can really start.
    queue = _Room(circuits, others)
    given = dict.fromkeys(cars, 0)
    able = {id: car for id, car in cars.items() if car.most >= LEAST and room.fits(car, LEAST)}
    for id, car in sorted(able.items(), key=lambda item: _turn(item[1])):
        if room.fits(car, LEAST) and (car.charging or queue.fits(car, LEAST)):
            room.take(car, LEAST)
            given[id] = LEAST
        queue.take(car, LEAST)

    for priority in sorted({car.priority for car in able.values()}, reverse=True):
        rising = [id for id, amps in given.items() if amps and cars[id].priority == priority]
        while rising:
            rising = [id for id in rising if given[id] < cars[id].most and room.fits(cars[id], 1)]
            for id in rising:
                if room.fits(cars[id], 1):  # one before it may have taken the last
                    room.take(cars[id], 1)
                    given[id] += 1
    return given


def carried(
    circuits: Mapping[Any, Circuit], loads: Iterable[Load]
) -> dict[tuple[Hashable, Phase], int]:
    """The amps on the phases of circuits. It checks `share` and shares no code with it."""
    amps: defaultdict[tuple[Hashable, Phase], int] = defaultdict(int)
    for load in loads:
        circuit: Hashable | None = load.circuit
        while circuit is not None:
            for phase in load.phases:
                amps[circuit, phase] += load.amps
            circuit = circuits[circuit].parent
    return amps


def overloaded(
    circuits: Mapping[Any, Circuit], loads: Iterable[Load]
) -> set[tuple[Hashable, Phase]]:
    """The phases of circuits that carry too much."""
    return {
        place for place, amps in carried(circuits, loads).items() if amps > circuits[place[0]].amps
    }


def _turn(car: Car) -> tuple[int, int, float]:
    """The order in which cars get to charge, the first one first."""
    if car.charging:
        # Its turn isn't over yet, or it is and the one that has charged longest makes room.
        return (-car.priority, 0, 0) if car.since < TURN else (-car.priority, 2, car.since)
    return -car.priority, 1, -car.since


class _Room:
    """What is left on each phase of each circuit."""

    def __init__(self, circuits: Mapping[Any, Circuit], others: Iterable[Load]) -> None:
        self._circuits = circuits
        self._left = {(id, phase): c.amps for id, c in circuits.items() for phase in _PHASES}
        for load in others:
            self.take(load, load.amps)

    def fits(self, what: Car | Load, amps: int) -> bool:
        return all(self._left[place] >= amps for place in self._places(what))

    def take(self, what: Car | Load, amps: int) -> None:
        for place in self._places(what):
            self._left[place] -= amps

    def _places(self, what: Car | Load) -> Sequence[tuple[Hashable, Phase]]:
        places = []
        circuit: Hashable | None = what.circuit
        while circuit is not None:
            places += [(circuit, phase) for phase in what.phases]
            circuit = self._circuits[circuit].parent
        return places


_PHASES: tuple[Phase, ...] = ("L1", "L2", "L3")
