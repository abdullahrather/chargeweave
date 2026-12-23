"""The sharing of a site's power: first cases worked out by hand, then rules for any site."""

from dataclasses import replace

from hypothesis import given, settings
from hypothesis import strategies as st

from chargeweave.sharing import LEAST, TURN, Car, Circuit, Load, Phase, overloaded, share

ALL: frozenset[Phase] = frozenset({"L1", "L2", "L3"})
L1: frozenset[Phase] = frozenset({"L1"})
L2: frozenset[Phase] = frozenset({"L2"})


def car(
    most: int = 32, phases: frozenset[Phase] = ALL, circuit: str = "main", **more: float
) -> Car:
    return Car(circuit, phases, most, **{"since": 0, **more})  # type: ignore[arg-type]


def test_cars_share_equally_and_leave_what_they_cannot_use() -> None:
    main = {"main": Circuit(63)}
    assert share(main, [], {"a": car()}) == {"a": 32}
    assert share(main, [], {"a": car(), "b": car(), "c": car()}) == {"a": 21, "b": 21, "c": 21}
    assert share(main, [], {"a": car(), "b": car(), "c": car(11)}) == {"a": 26, "b": 26, "c": 11}


def test_each_phase_counts_on_its_own() -> None:
    main = {"main": Circuit(32)}
    cars = {"a": car(phases=L1), "b": car(phases=L1), "c": car(phases=L2)}
    assert share(main, [], cars) == {"a": 16, "b": 16, "c": 32}


def test_circuits_above_count_too() -> None:
    circuits = {"main": Circuit(50), "left": Circuit(20, "main"), "right": Circuit(40, "main")}
    cars = {"a": car(circuit="left"), "b": car(circuit="left"), "c": car(circuit="right")}
    assert share(circuits, [], cars) == {"a": 10, "b": 10, "c": 30}


def test_the_building_comes_first() -> None:
    building = Load("main", ALL, 40)
    main = {"main": Circuit(63)}
    assert share(main, [building], {"a": car(), "b": car()}) == {"a": 12, "b": 11}
    assert share(main, [replace(building, amps=58)], {"a": car()}) == {"a": 0}
    assert share(main, [replace(building, amps=99)], {"a": car()}) == {"a": 0}


def test_priority_comes_first_but_leaves_the_others_the_least() -> None:
    main = {"main": Circuit(40)}
    cars = {"guest": car(), "van": car(priority=1), "other guest": car()}
    assert share(main, [], cars) == {"guest": 6, "van": 28, "other guest": 6}
    # Only one can charge: the van, however long the others have waited.
    late = {"guest": car(since=9e9), "van": car(priority=1)}
    assert share({"main": Circuit(10)}, [], late) == {"guest": 0, "van": 10}


def test_a_car_gets_the_least_or_nothing() -> None:
    main = {"main": Circuit(15)}
    cars = {"a": car(since=2), "b": car(since=1), "c": car(since=3)}
    assert share(main, [], cars) == {"a": 8, "b": 0, "c": 7}
    assert share(main, [], {"a": car(5)}) == {"a": 0}


def test_a_car_keeps_its_turn_and_then_makes_room() -> None:
    main = {"main": Circuit(10)}
    waiting = car(since=9e9)
    assert share(main, [], {"a": car(since=TURN - 1, charging=True), "b": waiting}) == {
        "a": 10,
        "b": 0,
    }
    assert share(main, [], {"a": car(since=TURN, charging=True), "b": waiting}) == {"a": 0, "b": 10}
    # Nobody waits, so it goes on.
    assert share(main, [], {"a": car(since=TURN, charging=True)}) == {"a": 10}


def test_a_car_that_needs_all_phases_is_not_passed_for_ever() -> None:
    main = {"main": Circuit(10)}
    cars = {
        "on L1": car(phases=L1, since=TURN, charging=True),
        "on L2": car(phases=L2, since=5, charging=True),
        "on all": car(since=300),
        "next on L1": car(phases=L1, since=200),
    }
    # It can't start before L2 is free, so the car on L1 goes on. But no other takes its place.
    assert share(main, [], cars) == {"on L1": 10, "on L2": 10, "on all": 0, "next on L1": 0}
    del cars["on L1"]
    assert share(main, [], cars) == {"on L2": 10, "on all": 0, "next on L1": 0}
    cars["on L2"] = replace(cars["on L2"], since=TURN)
    assert share(main, [], cars) == {"on L2": 0, "on all": 10, "next on L1": 0}


circuit_names = st.sampled_from(["main", "left", "right", "below"])
phase_sets = st.sets(st.sampled_from(sorted(ALL)), min_size=1).map(frozenset)
sites = st.tuples(*[st.integers(1, 200)] * 4).map(
    lambda amps: {
        "main": Circuit(amps[0]),
        "left": Circuit(amps[1], "main"),
        "right": Circuit(amps[2], "main"),
        "below": Circuit(amps[3], "left"),
    }
)
all_loads = st.lists(st.builds(Load, circuit_names, phase_sets, st.integers(0, 60)), max_size=4)
some_cars = st.dictionaries(
    st.integers(0, 99),
    st.builds(
        Car,
        circuit_names,
        phase_sets,
        most=st.integers(0, 80),
        since=st.floats(0, 3 * TURN),
        charging=st.booleans(),
        priority=st.integers(0, 2),
    ),
    max_size=15,
)


@given(sites, all_loads, some_cars)
def test_no_circuit_ever_carries_too_much(
    circuits: dict[str, Circuit], others: list[Load], cars: dict[int, Car]
) -> None:
    amps = share(circuits, others, cars)
    assert amps.keys() == cars.keys()
    assert all(a == 0 or LEAST <= a <= cars[id].most for id, a in amps.items())
    taken = [Load(cars[id].circuit, cars[id].phases, a) for id, a in amps.items() if a]
    # The others alone may be too much already. Then no car takes anything there.
    too_much = overloaded(circuits, [*others, *taken])
    for load in taken:
        everywhere_it_takes = overloaded(circuits, [replace(load, amps=1000)])
        assert not too_much & everywhere_it_takes


@given(sites, all_loads, some_cars)
def test_nothing_is_left_over_that_a_charging_car_could_take(
    circuits: dict[str, Circuit], others: list[Load], cars: dict[int, Car]
) -> None:
    amps = share(circuits, others, cars)
    taken = [Load(cars[id].circuit, cars[id].phases, a) for id, a in amps.items()]
    for id, a in amps.items():
        if 0 < a < cars[id].most:
            more = Load(cars[id].circuit, cars[id].phases, 1)
            assert overloaded(circuits, [*others, *taken, more])


@given(sites, all_loads, some_cars)
def test_equal_cars_get_the_same(
    circuits: dict[str, Circuit], others: list[Load], cars: dict[int, Car]
) -> None:
    amps = share(circuits, others, cars)
    for id, one in cars.items():
        for other_id, other in cars.items():
            same = replace(one, since=0, charging=False) == replace(other, since=0, charging=False)
            if same and amps[id] and amps[other_id]:
                assert abs(amps[id] - amps[other_id]) <= 1


@settings(max_examples=50)
@given(sites, all_loads, some_cars)
def test_every_car_that_could_charge_gets_its_turn(
    circuits: dict[str, Circuit], others: list[Load], cars: dict[int, Car]
) -> None:
    cars = {id: replace(car, priority=0) for id, car in cars.items()}
    able = {id for id, car in cars.items() if share(circuits, others, {id: car})[id]}
    charged = set()
    step = TURN / 3
    # At worst all others go first, one after the other.
    for _ in range(3 * (len(cars) + 3)):
        amps = share(circuits, others, cars)
        charged |= {id for id, a in amps.items() if a}
        cars = {
            id: replace(
                car,
                charging=amps[id] > 0,
                since=step + (car.since if car.charging == (amps[id] > 0) else 0),
            )
            for id, car in cars.items()
        }
    assert charged == able
