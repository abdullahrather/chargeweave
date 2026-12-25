"""When cars should charge. The first cases are small enough to work out by hand."""

import subprocess
import sys
from collections.abc import Hashable

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from chargeweave.optimising import (
    THROUGH,
    VOLTS,
    Battery,
    Stay,
    Store,
    comes_first,
    optimise,
)
from chargeweave.sharing import LEAST, Circuit, Load, Phase, carried
from chargeweave.timetables import LOSSES

ALL: frozenset[Phase] = frozenset({"L1", "L2", "L3"})
# One amp on three phases for an hour.
KWH = 3 * VOLTS / 1000
SITE: dict[Hashable, Circuit] = {"main": Circuit(32)}


def near(amps: float) -> object:
    return pytest.approx(amps, abs=1e-4)


def test_a_car_charges_when_it_is_cheapest() -> None:
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=4)
    plan = optimise(SITE, [], {"car": car}, [0.30, 0.10, 0.20, 0.25], slot=1)
    assert plan == {"car": [near(0), near(16), near(0), near(0)]}


def test_it_waits_only_as_long_as_it_stays() -> None:
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=2)
    plan = optimise(SITE, [], {"car": car}, [0.30, 0.20, 0.01, 0.01], slot=1)
    assert plan["car"] == [near(0), near(16), 0, 0]
    # In the last hour it is there for half of the time.
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=1.5)
    plan = optimise(SITE, [], {"car": car}, [0.30, 0.20, 0.01, 0.01], slot=1)
    assert plan["car"] == [near(8), near(16), 0, 0]


def test_at_the_same_price_it_charges_at_once() -> None:
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=4)
    plan = optimise(SITE, [], {"car": car}, [0.2] * 4, slot=1)
    assert plan["car"] == [near(16), near(0), near(0), near(0)]


def test_the_one_that_leaves_first_gets_the_cheap_hour() -> None:
    """Both would like the first hour, but there is only room for one."""
    small: dict[Hashable, Circuit] = {"main": Circuit(16)}
    stays = {
        "stays": Stay("main", ALL, 16, kwh=16 * KWH, hours=3),
        "leaves": Stay("main", ALL, 16, kwh=16 * KWH, hours=1),
    }
    plan = optimise(small, [], stays, [0.10, 0.30, 0.20], slot=1)
    assert plan == {"stays": [near(0), near(0), near(16)], "leaves": [near(16), 0, 0]}


def test_the_building_and_each_circuit_on_the_way_leave_room() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(40), "garage": Circuit(20, "main")}
    building = [[Load("main", frozenset({"L2"}), amps)] for amps in (30, 0)]
    car = Stay("garage", ALL, 32, kwh=100, hours=2)
    assert optimise(circuits, building, {"car": car}, [0.1, 0.1], slot=1)["car"] == [
        near(10),
        near(20),
    ]


def test_no_car_is_asked_to_charge_with_less_than_it_can() -> None:
    """Ten amps for two that need five each: one now, one later."""
    tight: dict[Hashable, Circuit] = {"main": Circuit(10)}
    stays = {name: Stay("main", ALL, 16, kwh=5 * KWH, hours=2) for name in "ab"}
    now = sorted(amps[0] for amps in optimise(tight, [], stays, [0.1, 0.2], slot=1).values())
    assert now == [near(0), near(LEAST)]


def test_a_car_that_needs_little_gets_it_too() -> None:
    """A tenth of what it takes in an hour with the least."""
    car = Stay("main", ALL, 16, kwh=0.6 * KWH, hours=3)
    assert optimise(SITE, [], {"car": car}, [0.1, 0.2, 0.3], slot=1)["car"][0] == near(LEAST)
    assert optimise(SITE, [], {"car": car}, [0.2, 0.1, 0.3], slot=1)["car"][0] == near(0)
    done = Stay("main", ALL, 16, kwh=0, hours=3)
    assert optimise(SITE, [], {"car": done}, [-0.1, 0.2, 0.3], slot=1)["car"][0] == near(0)


def test_a_car_that_can_not_get_enough_gets_what_it_can() -> None:
    car = Stay("main", ALL, 16, kwh=1000, hours=2)
    plan = optimise(SITE, [], {"car": car}, [9.0, 9.0], slot=1)
    assert plan["car"] == [near(16), near(16)]
    assert optimise(SITE, [], {}, [0.1]) == {}
    assert optimise(SITE, [], {"car": car}, []) == {"car": []}


def test_it_is_paid_to_take_power_but_not_more_than_it_needs() -> None:
    car = Stay("main", ALL, 16, kwh=8 * KWH, hours=2)
    plan = optimise(SITE, [], {"car": car}, [0.1, -0.1], slot=1)
    assert plan["car"] == [near(0), near(8)]


def test_cars_that_cost_the_same_do_not_take_turns() -> None:
    """There is room for one of two, now or later."""
    small: dict[Hashable, Circuit] = {"main": Circuit(16)}
    for charges in "ab":
        stays = {
            name: Stay("main", ALL, 16, 16 * KWH, hours=2, charging=name == charges)
            for name in "ab"
        }
        now = {id: amps[0] for id, amps in optimise(small, [], stays, [0.1, 0.1], slot=1).items()}
        assert now == {"a": near(0), "b": near(0)} | {charges: near(16)}


def test_a_charging_car_stops_when_that_saves_enough() -> None:
    """It can't go on with the least and only say that it doesn't need it."""
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=3, charging=True)
    assert optimise(SITE, [], {"car": car}, [0.11, 0.10, 0.3], slot=1)["car"][0] == near(0)
    # For six amps in an hour, about four kWh, that is a fifth of a cent for each.
    assert optimise(SITE, [], {"car": car}, [0.101, 0.10, 0.3], slot=1)["car"][0] == near(LEAST)


def test_solar_power_costs_what_it_would_have_been_sold_for() -> None:
    """There is enough for eight amps now, and electricity costs less in an hour."""
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=2)

    def now(prices: list[float], sold: float) -> float:
        own = [8 * KWH, 0]
        return optimise(SITE, [], {"car": car}, prices, slot=1, own=own, sold=sold)["car"][0]

    assert now([0.30, 0.10], 0.08) == near(8)
    assert now([0.30, 0.10], 0.12) == near(0)
    # When the grid costs even less than it is sold for.
    assert now([0.10, 0.20], 0.12) == near(16)


def test_solar_power_is_there_only_once() -> None:
    stays = {name: Stay("main", ALL, 16, kwh=8 * KWH, hours=2) for name in "ab"}
    plan = optimise(SITE, [], stays, [0.30, 0.10], slot=1, own=[8 * KWH, 0], sold=0.08)
    assert sorted(amps[0] for amps in plan.values()) == [near(0), near(8)]


def test_a_battery_buys_when_it_is_cheap_for_when_it_is_not() -> None:
    battery = Battery("main", most=10, kwh=10 * KWH, charged=0)
    building = [-20 * KWH] * 3

    def planned(prices: list[float], battery: Battery = battery) -> list[float]:
        own = building
        return optimise(SITE, [], {}, prices, slot=1, own=own, batteries={"b": battery})["b"]

    assert planned([0.10, 0.40, 0.10])[:2] == [near(10), near(-10 * THROUGH**2)]
    # What is lost on the way, and its wear, would cost more than that saves.
    assert planned([0.30, 0.32, 0.30]) == [near(0), near(0), near(0)]
    # It keeps what is in it for when it is worth most.
    full = Battery("main", most=10, kwh=10 * KWH, charged=10 * KWH)
    assert planned([0.30, 0.60, 0.30], full)[:2] == [near(0), near(-10 * THROUGH)]


def test_a_battery_never_feeds_the_grid() -> None:
    full = Battery("main", most=10, kwh=10 * KWH, charged=10 * KWH)
    plan = optimise(SITE, [], {}, [9.0], slot=1, own=[-3 * KWH], batteries={"b": full})
    assert plan["b"] == [near(-3)]
    assert optimise(SITE, [], {}, [9.0], slot=1, batteries={"b": full})["b"] == [near(0)]


def test_a_battery_keeps_solar_power_for_the_car_that_comes_later() -> None:
    battery = Battery("main", most=10, kwh=10 * KWH, charged=0)
    car = Stay("main", ALL, 16, kwh=16 * KWH, hours=2)
    plan = optimise(
        SITE,
        [[], [Load("main", ALL, 16)]],
        {"car": car},
        [0.30, 0.30],
        slot=1,
        own=[26 * KWH, 0],
        sold=0.08,
        batteries={"battery": battery},
    )
    assert plan["car"][0] == near(16)
    assert plan["battery"][0] == near(10)


def test_a_battery_leaves_the_circuit_what_it_can_carry() -> None:
    battery = Battery("main", most=30, kwh=100, charged=0)
    building = [[Load("main", ALL, 12)], []]
    plan = optimise(SITE, building, {}, [0.1, 9.0], slot=1, own=[0, -90], batteries={"b": battery})
    assert plan["b"][0] == near(20)


stays_of = st.builds(
    Stay,
    st.sampled_from(["main", "garage"]),
    st.sampled_from([ALL, frozenset({"L1"}), frozenset({"L2"}), frozenset({"L3"})]),
    st.integers(0, 32),
    st.floats(0, 60),
    st.floats(0.1, 5),
)


def store(inside: float, *, least: float = 20, leaves_with: float = 40) -> Store:
    return Store(16, inside, least, leaves_with)


def level(car: Stay, amps: list[float], slot: float = 1) -> float:
    """How much is in its battery in the end."""
    assert car.store
    ways = [(max(one, 0) / LOSSES + min(one, 0) * LOSSES) * KWH * slot for one in amps]
    return car.store.inside + sum(ways)


def test_a_car_helps_out_when_it_is_dear_and_is_full_again_when_it_leaves() -> None:
    lamps = [[Load("main", ALL, 20)]] * 3
    own = [-20 * KWH] * 3
    car = Stay("main", ALL, 16, kwh=0, hours=3, store=store(40))
    [plan] = optimise(SITE, lamps, {"car": car}, [0.60, 0.05, 0.10], slot=1, own=own).values()
    assert plan[0] == near(-16)
    assert plan[1] == near(12), "what the lamps leave"
    assert level(car, plan) == pytest.approx(40, abs=1e-3)


def test_it_gives_nothing_for_a_small_difference() -> None:
    car = Stay("main", ALL, 16, kwh=0, hours=3, store=store(40))
    lamps = [-10 * KWH] * 3
    plan = optimise(SITE, [], {"car": car}, [0.30, 0.25, 0.25], slot=1, own=lamps)
    assert plan["car"] == [near(0)] * 3


def test_it_keeps_the_least_and_feeds_no_grid() -> None:
    low = Stay("main", ALL, 16, kwh=0, hours=3, store=store(24, leaves_with=24))
    dear = [0.90, 0.90, 0.05]
    [plan] = optimise(SITE, [], {"car": low}, dear, slot=1, own=[-30 * KWH] * 3).values()
    assert sum(plan[:2]) * KWH * LOSSES == pytest.approx(-4, abs=1e-3)
    nothing_on = optimise(SITE, [], {"car": low}, dear, slot=1, own=[0.0] * 3)
    assert nothing_on["car"] == [near(0)] * 3
    # Below the least it only charges.
    empty = Stay("main", ALL, 16, kwh=0, hours=3, store=store(10, leaves_with=10))
    [plan] = optimise(SITE, [], {"car": empty}, dear, slot=1, own=[-30 * KWH] * 3).values()
    assert plan == [near(0)] * 3


def test_a_car_gives_to_the_one_next_to_it() -> None:
    stays = {
        "full": Stay("main", ALL, 16, kwh=0, hours=2, store=store(60, leaves_with=60)),
        "empty": Stay("main", ALL, 10, kwh=10 * KWH, hours=1),
    }
    plan = optimise(SITE, [], stays, [0.80, 0.05], slot=1, own=[0.0, 0.0])
    assert plan["empty"][0] == near(10)
    assert plan["full"][0] == near(-10)


def test_it_comes_first_only_if_it_would_leave_without_enough() -> None:
    short = Stay("main", ALL, 16, kwh=0, hours=1, store=store(40))
    assert not comes_first(short, [-10, 0, 0, 16], before=False)
    assert comes_first(short, [-10, -10, 0, 0], before=False)
    more_than_enough = Stay("main", ALL, 16, kwh=0, hours=1, store=store(60))
    assert not comes_first(more_than_enough, [-10, -10, 0, 0], before=False)


def test_the_plan_is_the_same_in_every_process() -> None:
    # Sets of texts have another order in each, and there are many plans that cost the same.
    code = """
from chargeweave.optimising import Stay, optimise
from chargeweave.sharing import Circuit
wires = [{"L1", "L2", "L3"}, {"L2", "L3"}, {"L1"}, {"L1", "L3"}, {"L2"}, {"L3"}]
cars = {id: Stay("main", frozenset(on), 16, 9, 4) for id, on in enumerate(wires * 2)}
print(optimise({"main": Circuit(40)}, [], cars, [0.3, 0.2, 0.2, 0.3] * 4))
"""
    plans = {
        subprocess.run(  # noqa: S603  # our own code
            [sys.executable, "-c", code],
            env={"PYTHONHASHSEED": str(seed)},
            check=True,
            capture_output=True,
        ).stdout
        for seed in range(4)
    }
    assert len(plans) == 1


@settings(max_examples=150, deadline=None)
@given(
    st.lists(stays_of, max_size=8),
    st.lists(st.floats(-0.2, 1), min_size=1, max_size=12),
    st.integers(0, 60),
    st.lists(st.floats(0, 30), max_size=12),
    st.floats(0, 0.3),
)
def test_whatever_comes_the_circuits_hold(
    cars: list[Stay], prices: list[float], building: int, own: list[float], sold: float
) -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(50), "garage": Circuit(25, "main")}
    load = Load("main", ALL, building)
    others = [[load]] * len(prices)
    stays = dict(enumerate(cars))
    plan = optimise(circuits, others, stays, prices, slot=0.5, own=own, sold=sold)
    for number in range(len(prices)):
        # Hundredths of an amp, because `carried` counts in whole numbers.
        loads = [
            Load(car.circuit, car.phases, round(plan[id][number] * 100))
            for id, car in enumerate(cars)
        ]
        for (circuit, _), amps in carried(circuits, loads).items():
            room = circuits[circuit].amps - (building if circuit == "main" else 0)
            assert amps <= max(room, 0) * 100 + len(cars)
    for id, car in enumerate(cars):
        assert all(-1e-6 <= amps <= car.most + 1e-6 for amps in plan[id])
        assert plan[id][0] < 1e-4 or plan[id][0] > LEAST - 1e-4
        hours = [min(max(car.hours - number * 0.5, 0), 0.5) for number in range(len(prices))]
        amp_hours = sum(amps * time for amps, time in zip(plan[id], hours, strict=True))
        # In the first slot it may stop before the end.
        spare = LEAST * hours[0]
        assert (amp_hours - spare) * VOLTS * len(car.phases) / 1000 <= car.kwh + 1e-3
