"""Which limits to ask the charging points of a site for, so that no circuit ever carries too much.

Not even when a station, a gateway or the server is gone the next moment. So a charging point
counts with the most it could take: with every limit it may have heard of until it has answered,
with its fallback as soon as its limit may have run out, and with all it can take if it never agreed
to a fallback. Asking for less is always fine. Asking for more has to wait until the circuits hold,
whatever is answered, now and at every later moment.

Limits above the fallback run out sooner than those below it. When nobody is there to renew them,
the high ones are gone before the low ones rise.

Plain functions like in sharing.py. Times are in seconds.
"""

from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from chargeweave.sharing import Car, Circuit, Load, Phase, carried, share

ALL: frozenset[Phase] = frozenset({"L1", "L2", "L3"})
# How wrong a station's clock may be, and how long a message is on its way.
MARGIN = 120
# How long limits above and below the fallback are good, and when they are renewed.
HIGH, LOW = 10 * 60, 40 * 60
RENEW = 0.5
# Times are rounded to this, so that there are few of them to look at.
ROUND = 30
# A fallback isn't raised for less than this many amps.
WORTH_IT = 2


@dataclass(frozen=True)
class Now:
    """A limit that runs out."""

    amps: int
    until: float


@dataclass(frozen=True)
class Want:
    """The car at a charging point."""

    # As in sharing.Car.
    since: float
    charging: bool = False
    priority: int = 0
    # The most it takes, if that is known.
    most: int | None = None


@dataclass(frozen=True)
class Point:
    circuit: Hashable
    phases: frozenset[Phase]
    # The most it can take from each phase.
    most: int
    # Whether it can be asked, and answers.
    listens: bool = True
    # What it agreed to.
    fallback: int | None = None
    now: Now | None = None
    # What it was asked for and may have heard.
    maybe_fallback: tuple[int, ...] = ()
    maybe_now: tuple[Now, ...] = ()
    # Of that, what it was just asked for, so its answer may be on the way.
    asked_fallback: int | None = None
    asked_now: Now | None = None
    want: Want | None = None

    @property
    def worst_fallback(self) -> int:
        """The most it takes when nothing else counts."""
        if self.fallback is None:
            return self.most
        return min(self.most, max(self.fallback, *self.maybe_fallback, 0))

    def worst(self, at: float) -> int:
        """The most that it could take then, if nobody asked it for anything more."""
        amps = [limit.amps for limit in self.maybe_now if at < limit.until + MARGIN]
        sure = self.now is not None and at < self.now.until - MARGIN
        # A limit it may have heard replaces the one before, and may run out earlier.
        if not sure or any(at >= limit.until - MARGIN for limit in self.maybe_now):
            amps.append(self.worst_fallback)
        if self.now and at < self.now.until + MARGIN:
            amps.append(self.now.amps)
        return min(self.most, max(amps))

    def changes(self) -> list[float]:
        """When `worst` may become something else."""
        limits = [*self.maybe_now, *([self.now] if self.now else [])]
        return [limit.until + margin for limit in limits for margin in (-MARGIN, MARGIN)]


@dataclass(frozen=True)
class Ask[Id: Hashable]:
    """Without `until` it is about the fallback."""

    point: Id
    amps: int
    until: float | None = None


def plan[Id: Hashable](
    circuits: Mapping[Hashable, Circuit],
    others: Iterable[Load],
    points: Mapping[Id, Point],
    at: float,
    others_at_most: Iterable[Load] | None = None,
) -> list[Ask[Id]]:
    """What to ask for now. Once something is answered or changes, there may be more.

    What else hangs on the circuits may take more than now, up to `others_at_most`. The fallbacks
    leave room for that, because nobody can lower them when the server is gone.
    """
    others = list(others)
    at_most = others if others_at_most is None else list(others_at_most)
    high = _rounded(at + HIGH)
    low = _rounded(at + LOW)
    forecast = _Forecast(circuits, others, points, at, (high, low))
    fallbacks = _fallbacks(circuits, at_most, points)
    asks: list[Ask[Id]] = []

    def ask(id: Id, amps: int, until: float | None = None) -> bool:
        wanted = Ask(id, amps, until)
        if forecast.holds_with(wanted):
            asks.append(wanted)
            return True
        return False

    for id, amps in sorted(fallbacks.items(), key=lambda item: item[1]):
        agreed = points[id].fallback
        if points[id].asked_fallback == amps:
            continue
        if agreed is None or amps < agreed or amps >= agreed + WORTH_IT:
            ask(id, amps)

    given = _given(circuits, others, points, at)
    # Less first, although the others can only have it once that is answered.
    for id, amps in sorted(given.items(), key=lambda item: item[1] - _amps_now(points[item[0]])):
        point = points[id]
        until = high if amps > point.worst_fallback else low
        if point.asked_now and point.asked_now.amps == amps and point.asked_now.until > at:
            continue
        if point.now and point.now.until > at:
            # One that is the same as the fallback may run out before the high ones do.
            good_for = (high if amps == point.worst_fallback else until) - at
            fresh = point.now.until - at > RENEW * good_for
            if point.now.amps == amps and fresh:
                continue
            # The others may count on it that the limit runs out. Then less is good for as long.
            if not ask(id, amps, until) and amps < point.now.amps:
                ask(id, amps, point.now.until)
        elif amps != point.worst_fallback:
            ask(id, amps, until)
    return asks


def room_for_battery[Id: Hashable](
    circuits: Mapping[Hashable, Circuit],
    others: Iterable[Load],
    points: Mapping[Id, Point],
    circuit: Hashable,
    at: float,
    until: float,
) -> tuple[int, int]:
    """The amps per phase that a battery on this circuit may take, and those that are free for sure
    until then, whatever the charging points make of what they were asked for.

    Cars come first: it may take what they leave.
    """
    others = list(others)
    given = _given(circuits, others, points, at)
    cars = [
        Load(point.circuit, point.phases, given[id] if id in given else point.worst(at))
        for id, point in points.items()
    ]
    times = [at, *(time for point in points.values() for time in point.changes())]
    worst = [
        [Load(point.circuit, point.phases, point.worst(time)) for point in points.values()]
        for time in {time for time in times if at <= time <= until}
    ]
    places = carried(circuits, [Load(circuit, ALL, 1)])

    def room(loads: Iterable[Load]) -> int:
        amps = carried(circuits, [*others, *loads])
        return max(min(circuits[place[0]].amps - amps.get(place, 0) for place in places), 0)

    return room(cars), min(room(loads) for loads in worst)


def _fallbacks[Id: Hashable](
    circuits: Mapping[Hashable, Circuit], others: Sequence[Load], points: Mapping[Id, Point]
) -> dict[Id, int]:
    """What everyone would get if they all charged at once."""
    deaf = [
        Load(point.circuit, point.phases, point.worst_fallback)
        for point in points.values()
        if not point.listens
    ]
    cars = {
        id: Car(point.circuit, point.phases, point.most, since=0)
        for id, point in points.items()
        if point.listens
    }
    return share(circuits, [*others, *deaf], cars)


def _given[Id: Hashable](
    circuits: Mapping[Hashable, Circuit],
    others: Sequence[Load],
    points: Mapping[Id, Point],
    at: float,
) -> dict[Id, int]:
    """What the charging points that can be relied on should get now."""
    rest, cars = who_shares(points, at)
    reliable = (id for id, point in points.items() if is_reliable(point))
    return dict.fromkeys(reliable, 0) | share(circuits, [*others, *rest], cars)


def is_reliable(point: Point) -> bool:
    return point.listens and point.fallback is not None


def who_shares[Id: Hashable](
    points: Mapping[Id, Point], at: float
) -> tuple[list[Load], dict[Id, Car]]:
    """What the charging points that can't be relied on may take, and the cars at the others."""
    rest, cars = [], {}
    for id, point in points.items():
        if not is_reliable(point):
            times = [at, *(time for time in point.changes() if at < time < at + HIGH + MARGIN)]
            amps = max(point.worst(time) for time in times)
            rest.append(Load(point.circuit, point.phases, amps))
        elif point.want:
            cars[id] = Car(
                point.circuit,
                point.phases,
                point.most if point.want.most is None else min(point.most, point.want.most),
                point.want.since,
                point.want.charging,
                point.want.priority,
            )
    return rest, cars


def _amps_now(point: Point) -> int:
    return point.now.amps if point.now else point.worst_fallback


def _rounded(time: float) -> float:
    return time // ROUND * ROUND


class _Forecast[Id: Hashable]:
    """The most that each circuit could carry at every moment from now on."""

    def __init__(
        self,
        circuits: Mapping[Hashable, Circuit],
        others: Sequence[Load],
        points: Mapping[Id, Point],
        at: float,
        untils: Iterable[float],
    ) -> None:
        self._circuits = circuits
        self._points = dict(points)
        times = {time for point in points.values() for time in point.changes()}
        times |= {until + margin for until in untils for margin in (-MARGIN, MARGIN)}
        # In between nothing changes.
        self._amps = {
            time: carried(
                circuits,
                [*others, *(Load(p.circuit, p.phases, p.worst(time)) for p in points.values())],
            )
            for time in {at, *(time for time in times if time > at)}
        }

    def holds_with(self, ask: Ask[Id]) -> bool:
        """Whether no circuit gets more than it can carry, or it gets no worse. Then it counts."""
        before = self._points[ask.point]
        if ask.until is None:
            after = replace(before, maybe_fallback=(*before.maybe_fallback, ask.amps))
        else:
            limit = Now(ask.amps, ask.until)
            after = replace(before, maybe_now=(*before.maybe_now, limit))
        more = {time: after.worst(time) - before.worst(time) for time in self._amps}
        places = carried(self._circuits, [Load(before.circuit, before.phases, 1)])
        for time, amps in more.items():
            for place in places:
                limit_there = self._circuits[place[0]].amps
                if amps > 0 and self._amps[time][place] + amps > limit_there:
                    return False
        for time, amps in more.items():
            for place in places:
                self._amps[time][place] += amps
        self._points[ask.point] = after
        return True
