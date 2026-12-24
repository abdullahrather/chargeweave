"""Batteries at a site. When to charge them in general is in test_optimising.py."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from chargeweave.batteries import SLOW, TOLD, WATTS, allow, may_take
from chargeweave.models import Battery
from chargeweave.sharing import Load, overloaded

from .test_balancing import Site, site
from .test_planning import ALL, World
from .test_waiting import USUAL, Waiting, waiting

__all__ = ["site", "waiting"]


class BatteryWorld(World):
    """There is a battery too, that wants something else all the time and isn't always heard."""

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.battery = Battery(
            circuit_id=self.chance.choice(["main", "left", "right"]),
            planned_watts=0,
            next_watts=0,
            told_watts=0,
            before_watts=0,
        )
        # What it really does, and until when.
        self.watts, self.until = 0, 0.0
        self.most = 0

    @property
    def now(self) -> datetime:
        return datetime.fromtimestamp(self.at, UTC)

    def loads(self) -> list[Load]:
        watts = self.watts if self.at < self.until else 0
        battery = Load(self.battery.circuit_id, ALL, max(watts, 0) // WATTS)
        self.most = max(self.most, battery.amps)
        return [*super().loads(), battery]

    def others(self) -> list[Load]:
        return [may_take(self.battery, self.now)]

    def planned(self, points: dict[Any, Any], *, settled: bool) -> None:
        if self.chance.random() < 0.3:
            self.battery.planned_watts = self.chance.randint(-40, 80) * 1000
            self.battery.planned_until = self.now + timedelta(minutes=11)
        allow([self.battery], self.circuits, [], points, self.now, settled=settled)

    def step(self) -> None:
        super().step()
        # The API may work while load management doesn't.
        if self.chance.random() < 0.6:
            battery, until = self.battery, self.battery.next_until
            order = battery.next_watts if until and until > self.now else 0
            # As hear_battery() in the database does it.
            if battery.told_watts > order and battery.told_until:
                merge = battery.before_until is not None and battery.before_until > self.now
                old = (battery.before_watts, battery.before_until) if merge else (0, None)
                battery.before_watts = max(old[0], battery.told_watts)
                battery.before_until = max(old[1] or battery.told_until, battery.told_until)
            battery.told_watts = order
            battery.told_until = self.now + TOLD
            if self.chance.random() < 0.8:
                self.watts, self.until = battery.told_watts, self.at + TOLD.total_seconds()


@settings(max_examples=150, deadline=None)
@given(st.integers(0, 2**32))
def test_no_circuit_carries_too_much_with_a_battery(seed: int) -> None:
    world = BatteryWorld(seed)
    world.commission()
    for _ in range(150):
        world.step()
        assert not overloaded(world.circuits, world.loads()), world.at


def test_the_battery_there_really_charges() -> None:
    worlds = [BatteryWorld(seed) for seed in range(20)]
    for world in worlds:
        world.commission()
        for _ in range(100):
            world.step()
            world.loads()
    assert sum(world.most > 10 for world in worlds) > 10


class Powerhouse:
    """The battery of a site, straight at the API."""

    def __init__(self, site: Site) -> None:
        self.site = site
        self.path = f"{site.base}/circuits/{site.circuit}/battery"
        assert self.put({"kwh": 10, "kw": 6}) == 204
        self.key = site.api.post(f"{self.path}/key", 200, site.token)["key"]

    def put(self, battery: dict[str, int] | None) -> int:
        return self.site.api.call("PUT", self.path, {"battery": battery}, self.site.token)[0]

    def report(self, percent: float = 50, watts: int = 0) -> int:
        body = {"percent": percent, "watts": watts}
        answer = self.site.api.post(f"{self.path}/reports", 200, self.key, **body)
        assert answer["seconds"] == 60
        return int(answer["watts"])

    def wants(self, watts: int) -> None:
        self.site.sql(
            "UPDATE batteries SET planned_watts = :watts,"
            " planned_until = now() + interval '10 minutes'",
            watts=watts,
        )

    def later(self, seconds: float) -> None:
        self.site.sql(
            "UPDATE batteries SET before_until = before_until - make_interval(secs => :seconds),"
            " told_until = told_until - make_interval(secs => :seconds),"
            " next_until = next_until - make_interval(secs => :seconds)",
            seconds=seconds,
        )


@pytest.fixture
def powerhouse(site: Site) -> Powerhouse:
    return Powerhouse(site)


def test_cars_come_before_the_battery(powerhouse: Powerhouse) -> None:
    site = powerhouse.site
    powerhouse.put({"kwh": 100, "kw": 60})
    site.station("a")
    powerhouse.wants(40 * WATTS)
    assert powerhouse.report() == 0, "nobody has allowed it anything"
    site.settle()
    site.balance()
    assert powerhouse.report() == 40 * WATTS
    # A car comes. First the battery has to hear of it, and only then the car gets more.
    site.car("a")
    site.balance()
    assert all((amps or 0) <= 0 for name, amps in site.asked().items() if name.endswith("now"))
    assert powerhouse.report() == 8 * WATTS
    powerhouse.later((TOLD + SLOW).total_seconds())
    assert site.settle() == {"a": 32}
    assert powerhouse.report() == 8 * WATTS


def test_a_lost_answer_is_no_danger(powerhouse: Powerhouse) -> None:
    """It may not have heard that it should take less, so the car has to wait until it stops."""
    site = powerhouse.site
    powerhouse.put({"kwh": 100, "kw": 60})
    site.station("a")
    powerhouse.wants(40 * WATTS)
    site.settle()
    site.balance()
    assert powerhouse.report() == 40 * WATTS
    site.car("a")
    for _ in range(3):
        site.balance()
        powerhouse.report()
        assert not [amps for name, amps in site.asked().items() if name == "a now" and amps]
    powerhouse.later((TOLD + SLOW).total_seconds())
    assert site.settle() == {"a": 32}


def test_the_circuits_show_what_it_takes(powerhouse: Powerhouse) -> None:
    site = powerhouse.site
    path = f"{site.base}/sites/{site.id}/power"

    def main() -> tuple[list[float], list[float]]:
        [circuit] = site.api.call("GET", path, token=site.token)[1]["circuits"]
        return circuit["used"], circuit["given"]

    assert main() == ([0, 0, 0], [0, 0, 0])
    powerhouse.wants(10 * WATTS)
    site.balance()
    powerhouse.report()
    powerhouse.report(watts=10 * WATTS)
    assert main() == ([10, 10, 10], [10, 10, 10])
    powerhouse.report(watts=-5 * WATTS)
    assert main() == ([-5, -5, -5], [10, 10, 10])


def test_what_it_gives_makes_no_room(powerhouse: Powerhouse) -> None:
    site = powerhouse.site
    for name in "ab":
        site.station(name)
        site.car(name)
    powerhouse.wants(-6000)
    # Each has the half of 40 A as its fallback, so there is nothing more to ask for.
    assert site.settle() == {}
    assert [row.amps for row in site.sql("SELECT amps FROM charging_limits")] == [20, 20]
    site.balance()
    assert powerhouse.report() == -6000


def test_without_load_management_it_stops(powerhouse: Powerhouse) -> None:
    powerhouse.site.station("a")
    powerhouse.wants(3000)
    powerhouse.site.settle()
    powerhouse.site.balance()
    assert powerhouse.report() == 3000
    powerhouse.later(5 * 60)
    assert powerhouse.report() == 0


def test_only_its_controller_may_report(powerhouse: Powerhouse) -> None:
    site, path = powerhouse.site, f"{powerhouse.path}/reports"
    body = {"percent": 50, "watts": 0}
    old = powerhouse.key
    powerhouse.key = site.api.post(f"{powerhouse.path}/key", 200, site.token)["key"]
    for wrong in ("", old, site.token):
        assert site.api.call("POST", path, body, wrong)[0] == 401
    other = f"{site.base}/circuits/{uuid4()}/battery/reports"
    assert site.api.call("POST", other, body, powerhouse.key)[0] == 401
    for invalid in ({"percent": 101}, {"percent": -1}, {"watts": 1.5}, {"percent": "NaN"}):
        assert site.api.call("POST", path, body | invalid, powerhouse.key)[0] == 422
    powerhouse.report(42.5, -1200)
    [shown] = site.api.call("GET", f"{site.base}/sites/{site.id}/batteries", token=site.token)[1]
    assert shown.pop("reported_at")
    assert shown == {
        "circuit_id": site.circuit,
        "kwh": 10,
        "kw": 6,
        "has_key": True,
        "percent": 42.5,
        "watts": -1200,
    }


def test_a_battery_comes_and_goes(powerhouse: Powerhouse) -> None:
    site = powerhouse.site
    for wrong in ({"kwh": 0, "kw": 6}, {"kwh": 10, "kw": 0}, {"kwh": 10, "kw": 4001}):
        assert powerhouse.put(wrong) == 422
    for size in ({"kwh": 20, "kw": 6}, {"kwh": 20, "kw": 6}, None, None):
        assert powerhouse.put(size) == 204
    assert site.api.post(f"{powerhouse.path}/key", 409, site.token)["code"] == "no_battery"
    log = site.api.call("GET", f"{site.base}/audit-log", token=site.token)[1]
    assert [entry["action"] for entry in log[:4]] == [
        "battery.removed",
        "battery.changed",
        "battery.key_replaced",
        "battery.changed",
    ]


def test_it_buys_when_it_is_cheap(waiting: Waiting) -> None:
    site = waiting.site
    powerhouse = Powerhouse(site)
    building = f"{site.base}/circuits/{site.circuit}/building"
    site.api.call("PUT", building, {"amps": 20}, site.token)

    def planned() -> int:
        waiting.plan()
        [row] = site.sql("SELECT planned_watts, planned_until > now() AS good FROM batteries")
        assert row.good
        return int(row.planned_watts)

    powerhouse.report(0)
    assert planned() == 0, "it costs less in two hours"
    site.sql("UPDATE exchange_prices SET euros_per_mwh = 10 WHERE starts_at <= now()")
    assert planned() == 6000
    powerhouse.report(90)
    dear = 5 * USUAL
    site.sql("UPDATE exchange_prices SET euros_per_mwh = :e WHERE starts_at <= now()", e=dear)
    assert planned() == -6000
    # Nobody plans one that is silent.
    site.sql(
        "UPDATE batteries SET reported_at = now() - interval '6 minutes', planned_until = NULL"
    )
    waiting.plan()
    [row] = site.sql("SELECT planned_until FROM batteries")
    assert row.planned_until is None
