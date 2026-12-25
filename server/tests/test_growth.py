"""What a site would need if more cars came."""

import random
from datetime import datetime, timedelta
from typing import Any

import pytest

from chargeweave.growth import Visit, charge, grown, queue, work_out
from chargeweave.prices import MARKET

from .test_alarms import Network
from .test_forecast import session
from .test_usage import get, network

__all__ = ["network"]


def test_so_many_more_cars_come() -> None:
    visits = [Visit(hour, 2, 10, 11) for hour in range(1000)]
    chance = random.Random(1)  # noqa: S311  # nothing secret
    assert grown(visits, 0, chance) == visits
    assert len(grown(visits, 2, chance)) == 3000
    half = grown(visits, 0.5, chance)
    assert len(half) == pytest.approx(1500, abs=60)
    assert half == sorted(half, key=lambda one: one.arrives)
    assert min(one.arrives for one in half) >= 0


def test_a_car_waits_only_so_long() -> None:
    visits = [Visit(0, 2, 10, 11), Visit(1, 2, 10, 11), Visit(1.9, 2, 10, 11)]
    one = queue(visits, 1, 0.25)
    # The second would wait an hour. The third waits six minutes and stays as long as it did.
    assert (len(one.served), one.turned_away) == (2, 1)
    assert one.waited == pytest.approx([0, 0.1])
    assert one.served[1].arrives == pytest.approx(2)
    two = queue(visits, 2, 0.25)
    assert two.turned_away == 0
    assert two.waited == pytest.approx([0, 0, 0.1])


def test_cars_share_the_connection() -> None:
    fast, slow = Visit(0, 1, 40, 40), Visit(0, 1, 5, 5)
    peak, lacks = charge([fast, slow])
    assert peak == pytest.approx(45)
    assert lacks == pytest.approx([0, 0])
    # The slow one needs less than its half, and the other one gets the rest.
    peak, lacks = charge([fast, slow], 25)
    assert peak == pytest.approx(25)
    assert lacks == pytest.approx([20, 0])


def test_nobody_charges_before_coming_or_after_leaving() -> None:
    visits = [Visit(0, 1, 11, 11), Visit(30, 1, 11, 11)]
    assert charge(visits)[0] == pytest.approx(11)
    # It could only take as much as it did if it stayed longer.
    assert charge([Visit(0, 1, 22, 11)])[1] == pytest.approx([11])


def test_what_is_needed() -> None:
    # Four cars at a time, each day from nine to eleven, with 11 kW each.
    visits = [Visit(day * 24 + 9, 2, 22, 11) for day in range(28) for _ in range(4)]
    now = work_out(visits, 28, 4, 0, 0, None)
    assert (now.cars, now.cars_then, now.points_needed) == (28, 28, 4)
    assert {one.points: one.turned_away_percent for one in now.points_options} == {
        **{2: 50, 3: 25},
        **{4: 0, 5: 0, 6: 0},
    }
    # 44 kW are 64 A, but nobody misses so little.
    assert (now.peak_kw, now.amps_needed) == (44, 63)
    assert [one.amps for one in now.connections] == [50, 63, 80]
    assert now.connections[0].short_percent == 100

    twice = work_out(visits, 28, 4, 1, 4, 8)
    assert twice.cars_then == 56
    assert twice.points == 8 and twice.points_needed
    # With a longer wait fewer are enough, and with three the connection may be smaller.
    assert twice.points_needed < 8
    assert work_out(visits, 28, 4, 0, 0, 3).amps_needed == 50


def test_the_same_question_gets_the_same_answer() -> None:
    chance = random.Random(2)  # noqa: S311  # nothing secret
    visits = [Visit(hour, chance.uniform(1, 9), 20, 11) for hour in range(300)]
    assert work_out(visits, 13, 5, 0.3, 0.25, None) == work_out(visits, 13, 5, 0.3, 0.25, None)


def plan(network: Network, query: str = "", status: int = 200) -> Any:
    return get(network, f"/sites/{network.sites['Harbour']}/growth{query}", status)


def test_the_cars_of_the_last_weeks_come_once_more(network: Network) -> None:
    network.connector("One", "available", 0)
    today = datetime.now(MARKET).replace(hour=0, minute=0, second=0, microsecond=0)
    for days in range(1, 15):
        began = today - timedelta(days=days) + timedelta(hours=9)
        # Eleven kWh within the first of two hours.
        full = began + timedelta(hours=1)
        session(network, began, began + timedelta(hours=2), (began, 0), (full, 11))
        network.sql("UPDATE meter_readings SET power_w = 11000 WHERE at = :at", at=began)
    # Today and those that are still there don't count.
    session(network, today, None)
    found = plan(network, "?growth=0")
    assert (found["days"], found["cars"], found["points_now"], found["points_needed"]) == (
        *(14, 7),
        *(1, 1),
    )
    assert (found["peak_kw"], found["amps_needed"]) == (11, 16)
    more = plan(network, "?growth=100&patience=0")
    assert more["cars_then"] == 14
    assert more["points_needed"] == 2
    assert plan(network, "?growth=100&points=5")["points"] == 5
    plan(network, "?growth=401", 422)


def test_a_new_site_has_no_plan(network: Network) -> None:
    found = plan(network)
    assert (found["days"], found["days_needed"], found["points_needed"]) == (0, 7, None)
    assert found["points_options"] == found["connections"] == []
