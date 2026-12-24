"""No circuit ever carries too much, whatever goes wrong."""

import random
from collections import Counter
from collections.abc import Hashable
from dataclasses import dataclass, replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from chargeweave.planning import HIGH, LOW, MARGIN, Ask, Now, Point, Want, plan
from chargeweave.sharing import LEAST, Circuit, Load, Phase, overloaded

ALL: frozenset[Phase] = frozenset({"L1", "L2", "L3"})
CAR = Want(since=0)


def obey(points: dict[str, Point], asks: list[Ask[str]]) -> None:
    """All stations answer at once."""
    for ask in asks:
        point = points[ask.point]
        if ask.until is None:
            points[ask.point] = replace(point, fallback=ask.amps)
        else:
            points[ask.point] = replace(point, now=Now(ask.amps, ask.until))


def until_settled(circuits: dict[Hashable, Circuit], points: dict[str, Point], at: float) -> int:
    """How many times the stations had to be asked."""
    for rounds in range(10):
        asks = plan(circuits, [], points, at)
        if not asks:
            return rounds
        obey(points, asks)
    raise AssertionError("it never comes to rest")


def amps_now(points: dict[str, Point]) -> dict[str, int]:
    return {name: point.now.amps if point.now else -1 for name, point in points.items()}


def test_a_new_site_step_by_step() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(40)}
    one = Point("main", ALL, 32)
    points = {"a": replace(one, want=CAR), "b": one, "c": one}

    # Nobody knows what they take, so first of all they need a fallback.
    asks = plan(circuits, [], points, 0)
    assert asks == [Ask("b", 13), Ask("c", 13), Ask("a", 14)]
    obey(points, asks)
    # The two without a car are asked for nothing at all. Only then there is more for the other.
    asks = plan(circuits, [], points, 0)
    assert asks == [Ask("b", 0, LOW), Ask("c", 0, LOW)]
    obey(points, asks)
    asks = plan(circuits, [], points, 0)
    assert asks == [Ask("a", 32, HIGH)]
    obey(points, asks)
    assert plan(circuits, [], points, 0) == []

    # Another car: first less for one, then more for the other.
    points["b"] = replace(points["b"], want=CAR)
    asks = plan(circuits, [], points, 1)
    assert [(ask.point, ask.amps) for ask in asks] == [("a", 20)]
    obey(points, asks)
    asks = plan(circuits, [], points, 1)
    assert [(ask.point, ask.amps) for ask in asks] == [("b", 20)]


def test_limits_are_renewed_in_time() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(40)}
    points = {
        "a": Point("main", ALL, 32, want=CAR),
        "b": Point("main", ALL, 32),
        "c": Point("main", ALL, 32),
    }
    until_settled(circuits, points, 0)
    asked = 0
    for at in range(0, 4 * 3600, 30):
        asks = plan(circuits, [], points, at)
        asked += len(asks)
        obey(points, asks)
        assert amps_now(points) == {"a": 32, "b": 0, "c": 0}
        assert all(point.now and point.now.until > at + MARGIN for point in points.values())
    # The one with a car every five minutes, the others every twenty.
    assert asked < 4 * (13 + 2 * 4)


def test_a_limit_that_became_the_fallback_is_not_renewed_at_once() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(32)}
    points = {"a": Point("main", ALL, 32, fallback=32, now=Now(32, HIGH), want=CAR)}
    assert plan(circuits, [], points, 60) == []
    assert plan(circuits, [], points, HIGH / 2 + 30) != []


def test_a_station_that_is_gone_keeps_its_share_until_its_limit_runs_out() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(40)}
    points = {name: Point("main", ALL, 32, want=CAR) for name in "ab"}
    points["b"] = replace(points["b"], want=None)
    until_settled(circuits, points, 0)
    assert amps_now(points) == {"a": 32, "b": 0}
    # Now a car comes to b, while a can't be told to take less.
    points["a"] = replace(points["a"], listens=False)
    points["b"] = replace(points["b"], want=CAR)
    until_settled(circuits, points, 60)
    assert amps_now(points)["b"] == 8
    later = HIGH + MARGIN
    until_settled(circuits, points, later)
    assert points["a"].fallback == 20
    assert amps_now(points)["b"] == 20


@pytest.mark.parametrize("never_agreed", [True, False])
def test_a_station_that_keeps_no_limit_counts_in_full(never_agreed: bool) -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(40)}
    stubborn = Point("main", ALL, 32, listens=False, fallback=None if never_agreed else 32)
    points = {"stubborn": stubborn, "a": Point("main", ALL, 32, want=CAR)}
    until_settled(circuits, points, 0)
    assert points["a"].fallback == 8
    assert points["a"].now in {None, Now(8, LOW)}


def test_the_most_that_a_charging_point_may_take() -> None:
    point = Point("main", ALL, 32)
    assert point.worst(0) == 32
    point = replace(point, fallback=10, now=Now(4, 2400))
    assert [point.worst(at) for at in (0, 2279, 2280, 9999)] == [4, 4, 10, 10]
    # It may go by a limit that runs out before the one it agreed to.
    point = replace(point, maybe_now=(Now(12, 600),))
    assert [point.worst(at) for at in (0, 479, 480, 719, 720, 9999)] == [12, 12, 12, 12, 10, 10]
    point = replace(point, maybe_now=(Now(0, 600),))
    assert [point.worst(at) for at in (0, 479, 480, 9999)] == [4, 4, 10, 10]
    point = replace(point, maybe_fallback=(20, 5))
    assert [point.worst(at) for at in (0, 479, 480, 9999)] == [4, 4, 20, 20]
    assert replace(point, most=16).worst(480) == 16


def test_less_is_asked_for_even_if_it_can_not_be_for_long() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(40)}
    small = replace(CAR, most=16)
    points = {
        "a": Point("main", ALL, 32, fallback=5, now=Now(32, 300), want=small),
        # Until it has a new limit, it may take 35 soon.
        "b": Point("main", ALL, 63, fallback=35, now=Now(0, 300)),
    }
    asks = [ask for ask in plan(circuits, [], points, 0) if ask.until is not None]
    assert asks == [Ask("a", 16, 300), Ask("b", 0, LOW)]


def test_a_large_site_is_planned_quickly() -> None:
    circuits: dict[Hashable, Circuit] = {"main": Circuit(1000)}
    circuits |= {row: Circuit(250, "main") for row in range(20)}
    points = {
        str(number): Point(number % 20, ALL, 32, want=CAR if number % 3 else None)
        for number in range(400)
    }
    assert until_settled(circuits, points, 0) <= 5


# A site where everything goes wrong


@dataclass
class Station:
    """What it really does, which the server doesn't know."""

    circuit: Hashable
    phases: frozenset[Phase]
    most: int
    clock: float  # seconds wrong
    fallback: int | None = None
    now: Now | None = None
    connected: bool = True
    refuses: bool = False

    def takes(self, at: float) -> int:
        """With a car that takes all it can get."""
        if self.now and at + self.clock < self.now.until:
            return min(self.now.amps, self.most)
        return self.most if self.fallback is None else min(self.fallback, self.most)


class World:
    def __init__(self, seed: int) -> None:
        self.chance = chance = random.Random(seed)  # noqa: S311  # the same trouble again for a seed
        main = chance.randint(20, 250)
        self.circuits: dict[Hashable, Circuit] = {"main": Circuit(main)}
        for name in ("left", "right"):
            self.circuits[name] = Circuit(chance.randint(10, main + 20), "main")
        self.stations: dict[str, Station] = {}
        self.points: dict[str, Point] = {}
        self.at = 0.0
        self.server_works = True
        self.seen: Counter[str] = Counter()
        for number in range(chance.randint(2, 12)):
            circuit = chance.choice(["main", "left", "right"])
            phases = ALL if chance.random() < 0.7 else frozenset({chance.choice(sorted(ALL))})
            most = chance.choice([16, 32, 63])
            name = str(number)
            wrong = chance.uniform(-110, 110)
            self.stations[name] = Station(circuit, phases, most, wrong)
            self.points[name] = Point(circuit, phases, most)

    def loads(self) -> list[Load]:
        return [Load(one.circuit, one.phases, one.takes(self.at)) for one in self.stations.values()]

    def others(self) -> list[Load]:
        """What the server counts besides the stations. There are batteries in test_batteries.py."""
        return []

    def planned(self, points: dict[str, Point], *, settled: bool) -> None:
        """After the stations were asked, by what was known before."""

    def commission(self) -> None:
        """At the beginning all goes well."""
        for _ in range(10):
            asks = plan(self.circuits, [], self.points, self.at)
            for ask in asks:
                self.deliver(ask, heard=True, answered=True)
            if not asks:
                return
        raise AssertionError("it never comes to rest")

    def deliver(self, ask: Ask[str], *, heard: bool, answered: bool) -> None:
        station, point = self.stations[ask.point], self.points[ask.point]
        limit = None if ask.until is None else Now(ask.amps, ask.until)
        if limit:
            point = replace(point, maybe_now=(*point.maybe_now, limit))
        else:
            point = replace(point, maybe_fallback=(*point.maybe_fallback, ask.amps))
        if heard and not station.refuses:
            if limit:
                station.now = limit
            else:
                station.fallback = ask.amps
        if heard and answered and station.refuses:
            # What it was asked for before that, it may still have.
            before = (point.maybe_now if limit else point.maybe_fallback)[:-1]
            point = (
                replace(point, maybe_now=before)  # type: ignore[arg-type]
                if limit
                else replace(point, maybe_fallback=before)  # type: ignore[arg-type]
            )
        elif heard and answered:
            point = (
                replace(point, now=limit, maybe_now=())
                if limit
                else replace(point, fallback=ask.amps, maybe_fallback=())
            )
        self.points[ask.point] = point

    def step(self) -> None:
        chance = self.chance
        self.at += chance.choice([0.2, 1, 5, 30, 200, 700])
        if chance.random() < 0.05:
            self.server_works = not self.server_works
            self.seen["server stopped or came back"] += 1
        for name, station in self.stations.items():
            if chance.random() < 0.08:
                station.connected = not station.connected
                self.seen["connection lost or back"] += 1
            if chance.random() < 0.02:
                station.refuses = not station.refuses
                self.seen["refuses or doesn't any more"] += 1
            if chance.random() < 0.2:
                want = None if self.points[name].want else Want(since=chance.uniform(0, 2000))
                self.points[name] = replace(self.points[name], want=want)
            listens = station.connected and chance.random() < 0.9
            self.points[name] = replace(self.points[name], listens=listens)
        if chance.random() < 0.03:
            # Somebody changes a fuse in the settings. Only a larger one can't be too late.
            place = chance.choice(list(self.circuits))
            old = self.circuits[place]
            self.circuits[place] = replace(old, amps=old.amps + chance.randint(0, 40))
        if not self.server_works:
            return
        before = dict(self.points)
        asks = plan(self.circuits, self.others(), self.points, self.at)
        self.planned(before, settled=not asks)
        for ask in asks:
            heard = self.stations[ask.point].connected and chance.random() < 0.85
            answered = chance.random() < 0.85
            self.seen["asked"] += 1
            self.seen["not heard"] += not heard
            self.seen["heard but not answered"] += heard and not answered
            self.deliver(ask, heard=heard, answered=answered)
            # Between any two messages it has to hold as well.
            assert not overloaded(self.circuits, self.loads()), self.at


@settings(max_examples=150, deadline=None)
@given(st.integers(0, 2**32))
def test_no_circuit_carries_too_much_whatever_goes_wrong(seed: int) -> None:
    world = World(seed)
    world.commission()
    for _ in range(150):
        world.step()
        assert not overloaded(world.circuits, world.loads()), world.at


@settings(max_examples=50, deadline=None)
@given(st.integers(0, 2**32))
def test_once_all_goes_well_again_the_cars_get_their_share(seed: int) -> None:
    world = World(seed)
    world.commission()
    for _ in range(60):
        world.step()
    for name, station in world.stations.items():
        station.refuses = False
        world.points[name] = replace(world.points[name], listens=True)
    for _ in range(3):
        world.at += LOW
        world.commission()
    cars = [name for name, point in world.points.items() if point.want]
    if cars:
        assert any(world.stations[name].takes(world.at) >= LEAST for name in cars) or all(
            min(world.circuits[place].amps for place in {point.circuit, "main"}) < LEAST
            for name, point in world.points.items()
            if name in cars
        )


def test_the_trouble_really_happens() -> None:
    seen: Counter[str] = Counter()
    for seed in range(20):
        world = World(seed)
        world.commission()
        for _ in range(100):
            world.step()
        seen += world.seen
    assert all(count > 20 for count in seen.values()), seen
