"""A week at a site: cars come, are given their share by a rule, and leave.

Cars and buildings are the simulator's. What the cars may take is worked out by the server's code.
"""

import math
import random
from collections.abc import Callable, Hashable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from functools import partial

from chargeweave.balancing import needs
from chargeweave.optimising import Battery, Stay, comes_first, optimise
from chargeweave.prices import QUARTER, quarter
from chargeweave.sharing import LEAST, Circuit, Load, Phase, carried, overloaded, share
from chargeweave.sharing import Car as Sharer
from chargeweave.solar import usual
from chargeweave.timetables import LOSSES
from chargeweave_simulator.battery import Battery as RealBattery
from chargeweave_simulator.building import measured, taken
from chargeweave_simulator.car import CONVERTED, STORED, VOLTS, Car
from chargeweave_simulator.city import City, Site
from chargeweave_simulator.grid import ROTATIONS
from chargeweave_simulator.station import Visit

from chargeweave_bench.hindsight import Night, least_missing
from chargeweave_bench.prices import HERE, Prices

# Limits change this often.
STEP = timedelta(minutes=5)
HOURS = STEP.total_seconds() / 3600
# A car lacks something if it is more than this.
ENOUGH_KWH = 0.5
# How wrong drivers are about when they leave.
LATE = timedelta(minutes=30)
# Quarters that are looked ahead. Nobody stays longer than 16 hours.
AHEAD = 66
# But vans stay over the weekend. The server looks no further than this.
TWO_DAYS = 2 * 96
ALL: tuple[Phase, ...] = ("L1", "L2", "L3")
LONG_AGO = datetime.min.replace(tzinfo=UTC)


# The charging point, and which of its cars.
type Place = tuple[str, int]
# Not a car, but planned like one.
BATTERY: Place = ("battery", 0)


@dataclass(frozen=True)
class Settings:
    """What was found on the weeks for tuning.

    Cars should have enough some time before their drivers want to leave. For both rules it is the
    shortest, in steps of 15 minutes, with which no more cars left short than with equal sharing.
    """

    optimised: timedelta = timedelta(minutes=45)
    cheapest: timedelta = timedelta(minutes=90)
    # What the building is expected to take later, as a share of the most it can.
    building: float = 0.5


@dataclass
class Guest:
    """A car at a charging point."""

    car: Car
    phases: frozenset[Phase]
    # The most amps that it can take from each phase, by what is written on it.
    most: int
    leaves: datetime
    # When its driver said it would leave.
    said: datetime
    # Amps that it was given, and took.
    given: int = 0
    took: float | None = None
    # When it last started or stopped charging.
    turned: datetime = LONG_AGO
    kwh: float = 0
    # A van, whose needs are worked out from its timetable.
    van: bool = False
    # Whether it comes before others.
    first: bool = False

    @property
    def lacks(self) -> float:
        """The kWh it still needs from the station."""
        missing = max(self.car.wanted_soc - self.car.soc, 0) / 100 * self.car.model.battery_wh
        return missing / STORED / CONVERTED / 1000

    @property
    def asks(self) -> float:
        """The kWh that the server takes it to need."""
        if not self.van:
            return self.lacks
        missing = max(self.car.wanted_soc - self.car.soc, 0) / 100 * self.car.model.battery_wh
        return missing / 1000 * LOSSES

    @property
    def can_take(self) -> int:
        """As the server finds out: a car that takes less than it may has reached its most."""
        limit = needs(self.took, self.given) if self.given >= LEAST else None
        return self.most if limit is None else min(self.most, limit)


@dataclass
class Result:
    cars: int = 0
    kwh: float = 0
    euros: float = 0
    # Cars that left without what they wanted, and what they lacked together.
    short: int = 0
    lacked: float = 0
    # The kWh that came from the roof.
    own: float = 0
    # And those that the battery gave.
    stored: float = 0
    # How often cars began to charge.
    starts: int = 0
    # Plans and limits that would have been too much for a circuit.
    too_much: int = 0
    # What vans had to lack together, however well it was shared.
    least: float = 0

    def __add__(self, other: Result) -> Result:
        return Result(
            self.cars + other.cars,
            self.kwh + other.kwh,
            self.euros + other.euros,
            self.short + other.short,
            self.lacked + other.lacked,
            self.own + other.own,
            self.stored + other.stored,
            self.starts + other.starts,
            self.too_much + other.too_much,
            self.least + other.least,
        )


@dataclass(frozen=True)
class Moment:
    """What a rule knows."""

    now: datetime
    limit: int
    # What the building takes, and the most it could.
    building: Sequence[Load]
    building_most: int
    guests: Mapping[Place, Guest]
    prices: Prices
    settings: Settings
    # The kWh of solar power that are left over in each quarter from now on, and what each earns.
    own: Sequence[float] = ()
    sold: float = 0
    on_top: float = 0
    battery: RealBattery | None = None
    # Quarters.
    ahead: int = AHEAD


# The most that each car should take now. Load management then says what it may.
type Rule = Callable[[Moment], dict[Place, int]]


def equal(moment: Moment) -> dict[Place, int]:
    """Everyone at once, as much as there is."""
    return {id: guest.can_take for id, guest in moment.guests.items()}


def cheapest(moment: Moment, *, early: timedelta | None = None) -> dict[Place, int]:
    """Each car takes the cheapest quarters before it leaves, at full power.

    Not knowing of the others, many choose the same ones, and there isn't enough for all of them.
    """
    found = {}
    early = moment.settings.cheapest if early is None else early
    for id, guest in moment.guests.items():
        stays = guest.said - early - moment.now
        slots = max(math.ceil(stays / timedelta(minutes=15)), 1)
        prices = moment.prices.expected(moment.now, slots)
        kwh = guest.can_take * VOLTS * len(guest.phases) / 1000 / 4
        needed = math.ceil(guest.asks / kwh) if kwh else 0
        # Of quarters at the same price the first.
        best = sorted(range(slots), key=lambda number: (prices[number], number))[:needed]
        found[id] = guest.can_take if 0 in best else 0
    return found


def optimised(moment: Moment, *, first: bool = False) -> dict[Place, int]:
    prices = [price + moment.on_top for price in moment.prices.expected(moment.now, moment.ahead)]
    later = Load("main", frozenset(ALL), round(moment.building_most * moment.settings.building))
    stays = {
        id: Stay(
            "main",
            guest.phases,
            guest.can_take,
            guest.asks,
            max((guest.said - moment.settings.optimised - moment.now) / timedelta(hours=1), 0.25),
            guest.given >= LEAST,
        )
        for id, guest in moment.guests.items()
    }
    circuits: dict[Hashable, Circuit] = {"main": Circuit(moment.limit)}
    building = [moment.building, *[[later]] * (moment.ahead - 1)]
    batteries: dict[Place, Battery] = {}
    if one := moment.battery:
        most = one.kw * 1000 / 3 / VOLTS
        batteries[BATTERY] = Battery("main", most, one.kwh, one.full * one.kwh)
    plan = optimise(
        circuits,
        building,
        stays,
        prices,
        own=moment.own,
        sold=moment.sold,
        batteries=batteries,
    )
    _check(circuits, building, stays, plan)
    now = {id: round(amps[0]) for id, amps in plan.items()}
    if first:
        for id, guest in moment.guests.items():
            guest.first = comes_first(stays[id], plan[id], before=guest.first)
            if guest.first:
                now[id] = guest.can_take
    return now


def _check(
    circuits: Mapping[Hashable, Circuit],
    building: Sequence[Sequence[Load]],
    stays: Mapping[Place, Stay],
    plan: Mapping[Place, Sequence[float]],
) -> None:
    """No plan may be above a limit, now or later. It shares no code with the optimiser."""
    for number, others in enumerate(building):
        # In thousandths of an amp, because loads are whole numbers.
        loads = [replace(load, amps=load.amps * 1000) for load in others]
        loads += [
            Load(stay.circuit, stay.phases, round(plan[id][number] * 1000))
            for id, stay in stays.items()
        ]
        if BATTERY in plan:
            loads.append(Load("main", frozenset(ALL), round(max(plan[BATTERY][number], 0) * 1000)))
        for (circuit, phase), amps in carried(circuits, loads).items():
            if amps > circuits[circuit].amps * 1000 + len(stays):
                raise ArithmeticError(
                    f"{amps / 1000} A planned on {phase}, {number} quarters ahead"
                )


RULES: dict[str, Rule] = {
    "equal": equal,
    "cheapest": cheapest,
    # Cheaper still, because many cars leave without what they wanted.
    "no reserve": partial(cheapest, early=timedelta()),
    "optimised": optimised,
}
# At sites with a solar roof.
SOLAR_RULES: dict[str, Rule] = {
    "equal": equal,
    "cheapest": cheapest,
    "roofless": lambda moment: optimised(replace(moment, own=())),
    "optimised": optimised,
}
# At sites with a battery.
BATTERY_RULES: dict[str, Rule] = {
    "equal": equal,
    "cheapest": cheapest,
    "unused": lambda moment: optimised(replace(moment, battery=None)),
    "optimised": optimised,
}

# At depots whose vans have timetables.
VAN_RULES: dict[str, Rule] = {
    "equal": equal,
    "cheapest": cheapest,
    "no first": optimised,
    "optimised": partial(optimised, first=True),
}


@dataclass
class Week:
    city: City
    site: Site
    monday: date
    prices: Prices
    settings: Settings = field(default_factory=Settings)
    # Whether the panels count. Then what is paid on top of the exchange price does too.
    solar: bool = False
    # Whether there is a battery, where the city has one.
    battery: bool = False
    # Whether the same vans come every day, where the city has some, or any as elsewhere.
    vans: bool = False
    _battery: RealBattery | None = None
    # What the building took in each quarter of the days before, on all phases.
    _took: dict[datetime, float] = field(default_factory=dict)

    def run(self, rule: Rule, days: int = 7) -> Result:
        assert self.site.grid_amps  # noqa: S101  # places without a limit aren't compared
        result = Result()
        now = _midnight(self.monday)
        ends = _midnight(self.monday + timedelta(days=days))
        coming = self._visits(now, ends)
        following = {point: next(visits, None) for point, visits in coming.items()}
        guests: dict[Place, Guest] = {}
        nights: dict[Place, Night] = {}
        if self.battery and self.site.battery:
            # Empty at first, and what is in it at the end counts for nothing.
            self._battery = RealBattery(*self.site.battery, full=0, _at=now.timestamp())
        while now < ends or guests:
            for id, guest in list(guests.items()):
                if guest.leaves <= now:
                    del guests[id]
                    self._add(result, guest)
                    # Only now it shows with what a van comes back.
                    following[id[0]] = next(coming[id[0]], None)
            for point, one in following.items():
                if one and one[1] <= now and point not in {point for point, _ in guests}:
                    id, _, guest = one
                    guests[id] = guest
                    guest.turned = now
                    following[point] = None
                    nights[id] = Night(now, guest.leaves, guest.lacks)
            if guests or self._battery:
                self._step(rule, now, guests, result)
            now += STEP
        if self.vans:
            [most] = {van.model.ac_w / 1000 for van in self.site.vans.values()}
            grid = self.site.grid_amps * VOLTS * 3 / 1000
            result.least = least_missing(list(nights.values()), STEP, most, grid)
        return result

    def _step(self, rule: Rule, now: datetime, guests: dict[Place, Guest], result: Result) -> None:
        assert self.site.grid_amps  # noqa: S101
        circuits: dict[Hashable, Circuit] = {"main": Circuit(self.site.grid_amps)}
        building_now = (measured if self.solar else taken)(self.city, self.site, now)
        building = [
            Load("main", frozenset({phase}), math.ceil(amps))
            for phase, amps in zip(ALL, building_now, strict=True)
        ]
        building = [replace(load, amps=max(load.amps, 0)) for load in building]
        left = self._left(now, sum(building_now)) if self.solar else []
        on_top, sold = (self.city.on_top, self.city.fed_in) if self.solar else (0, 0)
        most = rule(
            Moment(
                now,
                self.site.grid_amps,
                building,
                self.site.building_amps,
                guests,
                self.prices,
                self.settings,
                left,
                sold / 100,
                on_top / 100,
                self._battery,
                TWO_DAYS if self.vans else AHEAD,
            )
        )
        sharers = {
            id: Sharer(
                "main",
                guest.phases,
                most[id],
                (now - guest.turned).total_seconds(),
                guest.given >= LEAST,
                int(guest.first),
            )
            for id, guest in guests.items()
        }
        given = share(circuits, building, sharers)
        loads = [Load("main", guests[id].phases, amps) for id, amps in given.items()]
        result.too_much += bool(overloaded(circuits, [*building, *loads]))
        price = self.prices.at(now) + on_top / 100
        before = result.kwh
        for id, guest in guests.items():
            if (given[id] >= LEAST) != (guest.given >= LEAST):
                guest.turned = now
                result.starts += given[id] >= LEAST
            guest.given = given[id]
            watts = given[id] * VOLTS * len(guest.phases)
            wh = guest.car.charge(
                STEP.total_seconds(), watts, dc=False, outside_c=self.city.outside_c
            )
            kwh = wh / 1000
            guest.took = kwh / HOURS * 1000 / VOLTS / len(guest.phases)
            guest.kwh += kwh
            result.kwh += kwh
            result.euros += kwh * price
        if left:
            # The part of this quarter that is one step.
            own = min(max(left[0], 0) * STEP / QUARTER, result.kwh - before)
            result.own += own
            result.euros += own * (sold / 100 - price)
        if self._battery:
            net = sum(building_now) * VOLTS
            cars = (result.kwh - before) / HOURS * 1000
            full = max(carried(circuits, [*building, *loads]).values(), default=0)
            amps = min(most.get(BATTERY, 0), self.site.grid_amps - full)
            seconds = now.timestamp()
            self._battery.hear(amps * 3 * VOLTS, math.ceil(STEP.total_seconds()), seconds)
            self._battery.go_on(seconds, net + cars)
            took = self._battery.watts
            result.stored += max(-took, 0) / 1000 * HOURS

            def bill(watts: float) -> float:
                return watts / 1000 * HOURS * (price if watts > 0 else sold / 100)

            result.euros += bill(net + cars + took) - bill(net + cars)

    def _left(self, now: datetime, building: float) -> list[float]:
        """What the server's planner would expect to be left over, or below zero to be bought."""
        if quarter(now) not in self._took:
            first = quarter(now) - 7 * timedelta(days=1)
            for at in (first + number * QUARTER for number in range(7 * 96 + 1)):
                if at not in self._took:
                    looks = [measured(self.city, self.site, at + n * STEP) for n in range(3)]
                    self._took[at] = sum(map(sum, looks)) / len(looks)
        amps = [building]
        for number in range(1, AHEAD):
            expected = usual(self._took, quarter(now) + number * QUARTER, now)
            assert expected is not None  # noqa: S101
            amps.append(expected)
        return [-one * VOLTS / 1000 / 4 for one in amps]

    def _add(self, result: Result, guest: Guest) -> None:
        result.cars += 1
        if guest.lacks > ENOUGH_KWH:
            result.short += 1
            result.lacked += guest.lacks

    def _visits(
        self, begins: datetime, ends: datetime
    ) -> dict[str, Iterator[tuple[Place, datetime, Guest]]]:
        """Who comes to each charging point, and when."""
        found = {}
        for number, station in enumerate(self.site.stations):
            rotation = ROTATIONS[number % len(ROTATIONS)]
            wires = [phase for i in range(0, 6, 2) for phase in ALL if phase == rotation[i : i + 2]]
            for evse in range(1, self.site.points + 1):
                come = self._vans if self.vans else self._cars
                found[f"{station}-{evse}"] = come(station, evse, wires, begins, ends)
        return found

    def _cars(
        self, station: str, evse: int, wires: list[Phase], begins: datetime, ends: datetime
    ) -> Iterator[tuple[Place, datetime, Guest]]:
        chance = random.Random(f"{self.city.seed}-said-{station}-{evse}")  # noqa: S311
        visits = self.city.visits(self.site.kind, station, evse, begins)
        for count, visit in enumerate(visits):
            if visit.arrives >= ends:
                break
            said = visit.leaves + LATE * chance.uniform(-1, 1)
            yield (
                (f"{station}-{evse}", count),
                max(visit.arrives, begins),
                self._guest(visit, wires, said),
            )

    def _vans(
        self, station: str, evse: int, wires: list[Phase], begins: datetime, ends: datetime
    ) -> Iterator[tuple[Place, datetime, Guest]]:
        visits = self.city.van_visits(self.site.vans[station, evse], begins)
        for count, visit in enumerate(visits):
            if visit.arrives >= ends:
                break
            if visit.arrives < begins:
                # It had the days before for that.
                visit.car.soc = visit.car.wanted_soc
                continue
            # Timetables are in quarters of an hour, and vans leave a little later.
            guest = self._guest(visit, wires, quarter(visit.leaves))
            guest.van = True
            yield (f"{station}-{evse}", count), visit.arrives, guest

    def _guest(self, visit: Visit, wires: list[Phase], said: datetime) -> Guest:
        model = visit.car.model
        most = min(self.site.station_amps, round(model.ac_w / VOLTS / model.phases))
        return Guest(visit.car, frozenset(wires[: model.phases]), most, visit.leaves, said)


def _midnight(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), HERE).astimezone(UTC)
