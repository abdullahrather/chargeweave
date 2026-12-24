"""Why a car gets the power that it gets."""

from collections.abc import Hashable
from dataclasses import replace
from typing import Any

import pytest

from chargeweave.planning import ALL, Now, Point, Want
from chargeweave.reasons import Why, why
from chargeweave.sharing import Circuit, Load

from .test_balancing import Site, site
from .test_waiting import Waiting, waiting

__all__ = ["site", "waiting"]

CIRCUITS: dict[Hashable, Circuit] = {"main": Circuit(40), "row": Circuit(63, "main")}
POINT = Point("row", ALL, 32, fallback=10, want=Want(since=0))


def explain(
    points: dict[str, Point], planned: dict[str, int | None] | None = None, building: int = 0
) -> dict[str, Why]:
    loads = [Load("main", ALL, building)]
    return why(CIRCUITS, loads, points, planned or dict.fromkeys(points), 0)


def test_what_keeps_a_car_from_more() -> None:
    assert explain({"a": POINT}) == {"a": Why("station", 32)}
    slow = replace(POINT, want=Want(since=0, most=16))
    assert explain({"a": slow}) == {"a": Why("car", 16)}
    assert explain({"a": slow}, {"a": 16}) == {"a": Why("price", 16)}
    assert explain({"a": slow}, {"a": 20}) == {"a": Why("car", 16)}
    assert explain({"a": replace(POINT, want=None)}, {"a": 0}) == {"a": Why("price", 0)}


def test_a_full_circuit() -> None:
    # The row could carry more. It is the main fuse that is full.
    both = Why("circuit", 15, "main", cars=2, others=10)
    assert explain({"a": POINT, "b": POINT}, building=10) == {"a": both, "b": both}


def test_a_car_that_has_to_wait_for_its_turn() -> None:
    longer = replace(POINT, want=Want(since=60))
    found = explain({"a": POINT, "b": longer}, building=30)
    assert found == {
        "a": Why("turn", 0, "main", cars=1, others=30),
        "b": Why("circuit", 10, "main", cars=1, others=30),
    }


def test_a_car_that_comes_before_others() -> None:
    first = replace(POINT, want=Want(since=0, priority=1))
    assert explain({"a": first, "b": POINT, "c": POINT}, building=10) == {
        "a": Why("circuit", 18, "main", cars=3, others=10, comes_first=True),
        "b": Why("circuit", 6, "main", cars=3, others=10, first=1),
        "c": Why("circuit", 6, "main", cars=3, others=10, first=1),
    }
    assert explain({"a": first}) == {"a": Why("station", 32, comes_first=True)}


@pytest.mark.parametrize("change", [{"listens": False}, {"fallback": None}])
def test_a_station_that_can_not_be_relied_on(change: dict[str, Any]) -> None:
    deaf = replace(POINT, now=Now(16, 3600), **change)
    found = explain({"a": deaf, "b": POINT})
    assert found["a"] == Why("uncontrolled", 16)
    # What it may take isn't there for the other.
    assert found["b"] == Why("circuit", 24, "main", cars=1, others=16)


def reasons(site: Site) -> Any:
    session = site.api.call("GET", f"{site.base}/charging-sessions", token=site.token)[1][-1]
    path = f"{site.base}/charging-sessions/{session['id']}/reasons"
    status, found = site.api.call("GET", path, token=site.token)
    assert status == 200
    return found


def later(site: Site, minutes: int = 5) -> None:
    site.sql(f"UPDATE power_reasons SET at = at - interval '{minutes} minutes'")


def test_a_session_remembers_why(site: Site) -> None:
    for name in "ab":
        site.station(name)
    site.car("a")
    assert reasons(site) == []
    site.settle()
    [alone] = reasons(site)
    assert (alone["reason"], alone["most_amps"], alone["phases"]) == ("station", 32, 3)
    assert alone["until"] is None

    later(site)
    site.car("b")
    site.settle()
    before, now = reasons(site)
    assert before["until"] == now["since"]
    assert (now["reason"], now["circuit"], now["cars"]) == ("circuit", "Main", 2)
    assert (now["least_amps"], now["most_amps"], now["others"]) == (20, 20, 0)

    # Less room for the same reason is one entry.
    later(site)
    path = f"{site.base}/circuits/{site.circuit}"
    assert site.api.call("PATCH", path, {"name": "Main", "amps": 30}, site.token)[0] == 200
    site.settle()
    _, now = reasons(site)
    assert (now["least_amps"], now["most_amps"]) == (15, 20)

    site.sql("UPDATE charging_sessions SET ended_at = now()")
    assert reasons(site)[-1]["until"] is not None


def test_what_lasts_less_than_a_minute_is_replaced(site: Site) -> None:
    site.station("a")
    site.car("a")
    site.balance()
    assert [one["reason"] for one in reasons(site)] == ["uncontrolled"]
    site.settle()
    assert [one["reason"] for one in reasons(site)] == ["station"]
    site.balance()
    assert site.sql("SELECT count(*) FROM power_reasons") == [(1,)], "nothing new, no new row"


def test_a_station_that_leaves_its_circuit(site: Site) -> None:
    site.station("a")
    site.car("a")
    site.settle()
    later(site)
    site.wire("a", None)
    site.balance()
    last = reasons(site)[-1]
    assert (last["reason"], last["most_amps"]) == ("free", None)


def test_a_car_that_uses_one_phase(site: Site) -> None:
    site.station("a")
    site.car("a")
    site.takes("a", 16)
    site.settle()
    assert reasons(site)[-1]["phases"] == 1


@pytest.mark.parametrize(("watts", "reason"), [(9_000, "car"), (21_500, "station")])
def test_a_station_that_only_reports_power(site: Site, watts: int, reason: str) -> None:
    site.station("a")
    site.car("a")
    site.sql("UPDATE charging_sessions SET power_w = :watts, measured_at = now()", watts=watts)
    site.settle()
    assert (reasons(site)[-1]["reason"], reasons(site)[-1]["most_amps"]) == (reason, 32)


def test_a_car_that_waits_for_cheap_electricity(waiting: Waiting) -> None:
    waiting.site.station("a")
    waiting.car("a")
    waiting.plan()
    waiting.site.settle()
    last = reasons(waiting.site)[-1]
    assert (last["reason"], last["most_amps"], last["circuit"]) == ("price", 0, None)


def test_power_is_shared_also_when_it_can_not_be_explained(site: Site) -> None:
    site.station("a")
    site.car("a")
    site.sql("ALTER TABLE power_reasons ADD CONSTRAINT nothing CHECK (cars < 0) NOT VALID")
    try:
        site.balance()
        assert site.asked() == {"a fallback": 32}
    finally:
        site.sql("ALTER TABLE power_reasons DROP CONSTRAINT nothing")
    assert reasons(site) == []
