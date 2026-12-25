"""Why a car gets the power that it gets.

It looks at what planning.py decided and finds what keeps the car from getting more. A plain
function like there.
"""

from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from chargeweave.planning import Point, is_reliable, who_shares
from chargeweave.sharing import LEAST, Car, Circuit, Load, Phase, carried, share

# station: it gives all it can. car: it takes no more. price: with so much it gets what it needs
# while electricity is cheap, which may be nothing for now. circuit: one is full. turn: other cars
# charge first. gives: it gives something back. uncontrolled: the
# station doesn't keep limits, or can't be asked. free: it isn't on any circuit.
type Reason = Literal["station", "car", "price", "circuit", "turn", "gives", "uncontrolled", "free"]


@dataclass(frozen=True)
class Why:
    reason: Reason
    # What it may take from each phase, or for "gives" what it gives. None if nobody limits it.
    amps: int | None
    # Where there is no room for more.
    circuit: Hashable | None = None
    # How many cars charge there, and the amps that everything else there counts with.
    cars: int = 0
    others: int = 0
    # Whether it comes before others, and how many of those cars come before it.
    comes_first: bool = False
    first: int = 0


def why[Id: Hashable](
    circuits: Mapping[Hashable, Circuit],
    others: Iterable[Load],
    points: Mapping[Id, Point],
    planned: Mapping[Id, int | None],
    at: float,
) -> dict[Id, Why]:
    """For each car in `planned`, which says what it should get at most, by waiting.py."""
    rest, cars = who_shares(points, at)
    besides = [*others, *rest]
    given = share(circuits, besides, cars)
    charging = {id: car for id, car in cars.items() if given[id]}
    without_cars = carried(circuits, besides)

    def count(cars: Iterable[Car]) -> dict[tuple[Hashable, Phase], int]:
        return carried(circuits, [Load(car.circuit, car.phases, 1) for car in cars])

    all_there = count(charging.values())
    first_there = count(car for car in charging.values() if car.priority)
    full = carried(
        circuits,
        [*besides, *(Load(car.circuit, car.phases, given[id]) for id, car in charging.items())],
    )

    def explain(id: Id, most: int | None) -> Why:
        point = points[id]
        if not is_reliable(point):
            return Why("uncontrolled", point.worst(at))
        if id not in cars:
            return Why("price", 0)
        amps, first = given[id], cars[id].priority > 0
        if amps == cars[id].most:
            if amps == point.most:
                return Why("station", amps, comes_first=first)
            return Why("price" if amps == most else "car", amps, comes_first=first)
        places = carried(circuits, [Load(point.circuit, point.phases, 1)])
        # The first is the nearest.
        place = min(places, key=lambda place: circuits[place[0]].amps - full.get(place, 0))
        return Why(
            "circuit" if amps >= LEAST else "turn",
            amps,
            place[0],
            all_there.get(place, 0),
            without_cars.get(place, 0),
            first,
            0 if first else first_there.get(place, 0),
        )

    return {id: explain(id, most) for id, most in planned.items() if id in points}
