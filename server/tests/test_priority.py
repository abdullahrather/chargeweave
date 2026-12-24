"""Vehicles that would leave without enough get power before the others."""

from datetime import UTC, datetime, timedelta

import pytest

from .test_balancing import site
from .test_readiness import board, leaves_in
from .test_reasons import later
from .test_timetables import Fleet, fleet
from .test_waiting import waiting

__all__ = ["fleet", "site", "waiting"]


@pytest.fixture
def two(fleet: Fleet) -> Fleet:
    """The van and a visitor, of whom nobody knows anything, share 40 A."""
    path = f"{fleet.site.base}/sites/{fleet.site.id}/stay"
    assert fleet.site.api.call("PUT", path, {"stay": None}, fleet.site.token)[0] == 200
    fleet.site.station("b")
    fleet.site.car("b")
    fleet.waiting.alter("a", "soc = 40, measured_at = NULL")
    fleet.site.settle()
    reads(fleet, 20)
    return fleet


def reads(fleet: Fleet, van: int) -> None:
    fleet.waiting.reads("a", (van,) * 3)
    fleet.waiting.reads("b", (40 - van,) * 3)


def comes_first(fleet: Fleet) -> bool:
    fleet.waiting.plan()
    first: bool = board(fleet)[0]["comes_first"]
    return first


def test_a_van_that_would_not_have_enough_comes_first(two: Fleet) -> None:
    # It needs 44 kWh and gets 14 kW. At full power it takes two hours.
    leaves_in(two, 9)
    assert not comes_first(two)
    later(two.site)
    leaves_in(two, 3.25)
    assert comes_first(two)
    assert two.site.settle() == {"a": 32, "b": 8}
    # Newest first.
    path = f"{two.site.base}/charging-sessions"
    of_b, of_a = (
        two.site.api.call("GET", f"{path}/{session['id']}/reasons", token=two.site.token)[1]
        for session in two.site.api.call("GET", path, token=two.site.token)[1]
    )
    assert [(one["comes_first"], one["first"]) for one in of_a] == [(False, 0), (True, 0)]
    before, now = of_b
    assert (before["least_amps"], before["first"]) == (20, 0)
    assert (now["reason"], now["most_amps"], now["first"]) == ("circuit", 8, 1)


def test_it_stays_first_until_the_least_is_enough(two: Fleet) -> None:
    leaves_in(two, 3.25)
    assert comes_first(two)
    two.site.settle()
    reads(two, 32)
    two.waiting.alter("a", "soc = 45")
    assert comes_first(two), "it would be at risk again without that"
    assert two.site.settle() == {"a": 32, "b": 8}
    # Six amps are 4 kW, and it still needs 5 kWh.
    two.waiting.alter("a", "soc = 75")
    assert not comes_first(two)


def test_a_guess_is_no_reason_to_come_first(two: Fleet) -> None:
    two.waiting.stay(2, 100)
    assert not comes_first(two)
    # What somebody says about one car is no guess.
    session = two.site.sql(
        "SELECT charging_sessions.id FROM charging_sessions"
        " JOIN stations ON stations.id = station_id WHERE name = 'a'"
    )[0].id
    leaves = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    path = f"{two.site.base}/charging-sessions/{session}/wish"
    body = {"wish": {"leaves_at": leaves, "kwh": 100}}
    assert two.site.api.call("PUT", path, body, two.site.token)[0] == 200
    assert comes_first(two)


def test_without_a_new_plan_everyone_gets_the_same(two: Fleet) -> None:
    leaves_in(two, 3.25)
    assert comes_first(two)
    assert two.site.settle() == {"a": 32, "b": 8}
    two.site.sql("UPDATE charging_plans SET until = now()")
    assert two.site.settle() == {"a": 20, "b": 20}
