"""A city: its places, and when cars come to them.

Everything follows from the scenario and its seed, so the same scenario is always the same city.
"""

import asyncio
import logging
import math
import random
import time
import tomllib
from collections.abc import Awaitable, Callable, Coroutine, Iterator, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock
from functools import partial
from heapq import merge
from operator import attrgetter
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from chargeweave_simulator.car import MODELS, VAN, Car, Line, Model, height
from chargeweave_simulator.station import Settings, Span, Station, Talk, Visit

log = logging.getLogger(__name__)

SCENARIO = Path(__file__).with_name("hannover.toml")
# Nobody stays longer than this.
LONGEST = timedelta(hours=16)
# Vans come back with at least this much, in percent. Before that they charge on the way.
LOWEST = 5


@dataclass(frozen=True)
class Kind:
    """What sort of place it is: who comes, when, and for how long."""

    # Cars that come to a free charging point per hour, by the hour of the day.
    workdays: Line
    weekends: Line
    # The least, the most and the usual.
    hours: tuple[float, float, float]
    soc: tuple[float, float]
    wanted: Sequence[float]
    kilowatts: float
    models: Sequence[Model] = MODELS
    # The driver waits at the car, and leaves when it has enough.
    waits: bool = False


KINDS = {
    "home": Kind(
        workdays=((0, 0.01), (6, 0.01), (15, 0.04), (18, 0.25), (21, 0.12), (24, 0.01)),
        weekends=((0, 0.01), (9, 0.02), (14, 0.08), (19, 0.14), (24, 0.01)),
        hours=(2, 15, 11),
        soc=(25, 70),
        wanted=(80, 80, 100),
        kilowatts=11,
    ),
    "work": Kind(
        workdays=((0, 0), (5.5, 0), (7.5, 0.7), (9, 0.5), (11, 0.08), (16, 0.02), (19, 0), (24, 0)),
        weekends=((0, 0), (8, 0.02), (16, 0.02), (18, 0), (24, 0)),
        hours=(3, 10, 8.5),
        soc=(30, 75),
        wanted=(80, 80, 100),
        kilowatts=22,
    ),
    "shop": Kind(
        workdays=((0, 0), (7, 0), (10, 0.5), (15, 0.6), (18, 1), (20, 0.4), (21.5, 0), (24, 0)),
        weekends=((0, 0), (8, 0), (11, 1.1), (16, 0.9), (20, 0.2), (21.5, 0), (24, 0)),
        hours=(0.25, 1.5, 0.6),
        soc=(15, 65),
        wanted=(80,),
        kilowatts=50,
    ),
    "motorway": Kind(
        workdays=((0, 0.05), (5, 0.1), (8, 0.7), (12, 0.8), (17, 1.1), (21, 0.4), (24, 0.05)),
        weekends=((0, 0.05), (6, 0.1), (11, 1.4), (17, 1.5), (21, 0.5), (24, 0.05)),
        hours=(0.2, 1.2, 0.9),
        soc=(5, 30),
        wanted=(70, 80, 80),
        kilowatts=300,
        waits=True,
    ),
    # Vans that are out by day and charge at night.
    "depot": Kind(
        workdays=((0, 0), (15, 0), (17, 1.2), (19, 1.2), (21, 0), (24, 0)),
        weekends=((0, 0), (24, 0)),
        hours=(10, 14, 12),
        soc=(15, 55),
        wanted=(100,),
        kilowatts=22,
        models=(VAN,),
    ),
}


@dataclass(frozen=True)
class Place:
    """Sites of one kind, scattered around a position."""

    name: str
    kind: str
    address: str
    latitude: float
    longitude: float
    within_km: float
    sites: int
    # At each site.
    stations: int
    points: int = 2
    # What it may take from the grid, as a share of what all its charging points could take at once.
    # Without it, they are only limited by themselves.
    grid: float | None = None
    # The most that the building takes, as a share of that.
    building: float = 0
    # What the panels on its roof give at most, in kW. The building's meter counts them too.
    solar_kw: float = 0
    # What a battery there holds, and its most power. Only both together.
    battery_kwh: int | None = None
    battery_kw: int | None = None
    # How long cars usually stay at least, and what they need at most. Only both together.
    stay_hours: int | None = None
    stay_kwh: int | None = None
    # Each charging point has a van of its own, that goes on the same route every day.
    vans: bool = False
    # The name of one of the city's price lists. Without it, the first one counts.
    price_list: str | None = None
    # The share of drivers without a card, who pay with one of their bank.
    guests: float = 0


@dataclass(frozen=True)
class Van:
    """One that is out by day and charges at its own charging point at night."""

    name: str
    card: str
    # From Monday to Sunday, or none on days when it stays.
    leaves_at: tuple[clock | None, ...]
    # How full it has to be then.
    percent: int
    # How long its route takes, and what it needs from the battery, on a usual day.
    hours: float
    kwh: float
    model: Model = VAN

    def timetable(self, timezone: ZoneInfo, shift: timedelta) -> list[str | None]:
        """When it leaves by the real clock, from Monday to Sunday, if it is later here by the
        shift."""
        found: list[str | None] = [None] * 7
        # Any week. This one begins on a Monday, and no clocks change near it.
        for number, at in enumerate(self.leaves_at):
            if at:
                day = date(2027, 1, 11) + timedelta(days=number)
                real = datetime.combine(day, at, timezone) - shift
                found[real.weekday()] = real.strftime("%H:%M")
        return found


@dataclass(frozen=True)
class Trouble:
    # In the whole city.
    lost_signals_per_day: float = 0
    # How far around a site, and for how long at most.
    lost_signal_km: float = 3
    lost_signal_minutes: float = 30
    # Of each charging point.
    faults_per_day: float = 0
    fault_hours: float = 6
    lost_answers: float = 0
    wrong_clocks: bool = False


@dataclass(frozen=True)
class Site:
    name: str
    kind: Kind
    address: str
    latitude: float
    longitude: float
    # How they call themselves when they connect.
    stations: list[str]
    points: int
    # The most that each phase of its connection to the grid may carry.
    grid_amps: int | None = None
    # How much of that everything but the charging stations takes at most.
    building_amps: int = 0
    # The panels on its roof.
    solar_kw: float = 0
    # The kWh that a battery there holds, and its most kW.
    battery: tuple[int, int] | None = None
    # Hours and kWh, as the server wants to know them.
    stay: tuple[int, int] | None = None
    # By the station and the charging point.
    vans: Mapping[tuple[str, int], Van] = field(default_factory=dict)
    price_list: str | None = None
    guests: float = 0

    @property
    def station_amps(self) -> int:
        """The most that one of its charging points takes from each phase."""
        return math.ceil(Settings(power_w=self.kind.kilowatts * 1000).amps)


@dataclass(frozen=True)
class City:
    prefix: str
    seed: int
    timezone: ZoneInfo
    outside_c: float
    drivers: int
    places: list[Place]
    trouble: Trouble = Trouble()
    # In cents for a kWh: what a site pays besides the exchange price, and gets for solar power.
    on_top: float = 0
    fed_in: float = 0
    # What drivers pay, in the words of the server.
    price_lists: list[dict[str, Any]] = field(default_factory=list)

    @property
    def cards(self) -> list[str]:
        return [f"{self.prefix}-CARD-{number}" for number in range(1, self.drivers + 1)]

    def sites(self, size: int = 1) -> list[Site]:
        """The larger city has the smaller one's sites, and more of them."""
        found = []
        for index, place in enumerate(self.places, 1):
            chance = random.Random(f"{self.seed}-{place.name}")  # noqa: S311
            for number in range(1, place.sites * size + 1):
                kind = KINDS[place.kind]
                together = (
                    place.stations * place.points * Settings(power_w=kind.kilowatts * 1000).amps
                )
                grid = round(place.grid * together) if place.grid else None
                km = place.within_km * math.sqrt(chance.random())
                direction = chance.uniform(0, 2 * math.pi)
                identities = [
                    f"{self.prefix}-{index}-{number}-{station}"
                    for station in range(1, place.stations + 1)
                ]
                latitude = place.latitude + km * math.cos(direction) / 111.2
                east = 111.2 * math.cos(math.radians(place.latitude))
                found.append(
                    Site(
                        f"{place.name} {number}",
                        kind,
                        place.address,
                        round(latitude, 5),
                        round(place.longitude + km * math.sin(direction) / east, 5),
                        identities,
                        place.points,
                        grid,
                        round(place.building * grid) if grid else 0,
                        place.solar_kw,
                        (place.battery_kwh, place.battery_kw)
                        if place.battery_kwh and place.battery_kw
                        else None,
                        (place.stay_hours, place.stay_kwh)
                        if place.stay_hours and place.stay_kwh
                        else None,
                        self._vans(identities, place.points) if place.vans else {},
                        place.price_list,
                        place.guests,
                    )
                )
        return found

    def _vans(self, stations: list[str], points: int) -> dict[tuple[str, int], Van]:
        found: dict[tuple[str, int], Van] = {}
        for station in stations:
            for evse in range(1, points + 1):
                chance = random.Random(f"{self.seed}-van-{station}-{evse}")  # noqa: S311
                # In steps of a quarter of an hour, from 5:30 to 8:30.
                minutes = 330 + 15 * chance.randint(0, 12)
                leaves = clock(minutes // 60, minutes % 60)
                saturday = leaves if chance.random() < 0.25 else None
                found[station, evse] = Van(
                    f"Van {station.removeprefix(self.prefix + '-')}"
                    + (f"-{evse}" if points > 1 else ""),
                    f"{station}-{evse}-VAN",
                    (*[leaves] * 5, saturday, None),
                    chance.choice((80, 90, 90, 100)),
                    chance.uniform(8, 10.5),
                    chance.uniform(20, 50),
                )
        return found

    def van_visits(
        self, van: Van, begin: datetime, shift: timedelta = timedelta()
    ) -> Iterator[Visit]:
        """When a van is at its charging point, without an end.

        Each begins with what the last route has left in the battery. So ask for the next only when
        the last is over.
        """
        # From the last departure before the beginning on, and it was ready then.
        at = self._yesterday(begin + shift)
        day = at.astimezone(self.timezone).date()
        while van.leaves_at[day.weekday()] is None:
            day -= timedelta(days=1)
        soc = float(van.percent)
        while True:
            _, back, kwh = self._route(van, day)
            day += timedelta(days=1)
            while van.leaves_at[day.weekday()] is None:
                day += timedelta(days=1)
            left, _, _ = self._route(van, day)
            soc = max(soc - kwh * 1000 / van.model.battery_wh * 100, LOWEST)
            car = Car(van.model, round(soc, 1), van.percent, self.outside_c + 8)
            if left - shift > begin:
                yield Visit(back - shift, left - shift, car, van.card)
                soc = car.soc
            else:
                soc = van.percent

    def _route(self, van: Van, day: date) -> tuple[datetime, datetime, float]:
        """When it leaves that day and is back, and the kWh it needs."""
        chance = random.Random(f"{self.seed}-{van.card}-{day}")  # noqa: S311
        at = van.leaves_at[day.weekday()]
        assert at  # noqa: S101  # only days on which it leaves are asked for
        leaves = datetime.combine(day, at, self.timezone).astimezone(UTC)
        # Nobody leaves early, and some a little late.
        leaves += timedelta(minutes=chance.uniform(0, 10))
        back = leaves + timedelta(hours=van.hours * chance.uniform(0.9, 1.15))
        return leaves, back, van.kwh * chance.uniform(0.8, 1.2)

    def visits(
        self,
        kind: Kind,
        station: str,
        evse: int,
        begin: datetime,
        shift: timedelta = timedelta(),
        guests: float = 0,
    ) -> Iterator[Visit]:
        """The cars that come to a charging point, one after the other, without an end.

        They come as if it were later by the shift. The first may have come before the beginning.
        """
        chance = random.Random(f"{self.seed}-{station}-{evse}")  # noqa: S311
        # On its own, so that the same cars come with and without guests.
        who = random.Random(f"{self.seed}-guest-{station}-{evse}")  # noqa: S311
        most = max(cars for line in (kind.workdays, kind.weekends) for _, cars in line)
        at = self._yesterday(begin + shift)
        while True:
            at += timedelta(hours=chance.expovariate(most))
            here = at.astimezone(self.timezone)
            line = kind.weekends if here.weekday() >= 5 else kind.workdays
            if chance.random() * most >= height(line, here.hour + here.minute / 60):
                continue
            car = Car(
                chance.choice(kind.models),
                soc=round(chance.uniform(*kind.soc), 1),
                wanted_soc=chance.choice(kind.wanted),
                battery_c=self.outside_c + chance.uniform(0, 12),
            )
            stays = timedelta(hours=chance.triangular(*kind.hours))
            if kind.waits:
                stays = min(stays, self._until_done(car, kind) + timedelta(minutes=2))
            card = chance.choice(self.cards)
            is_guest = who.random() < guests
            arrives, at = at, at + stays
            if at - shift > begin:
                yield Visit(arrives - shift, at - shift, car, card, is_guest)

    def _yesterday(self, at: datetime) -> datetime:
        """Its first moment. What happens is worked out from there, so that starting again on the
        same day finds the same."""
        today = at.astimezone(self.timezone).replace(hour=0, minute=0, second=0, microsecond=0)
        return (today - timedelta(days=1)).astimezone(UTC)

    def faults(
        self, station: str, evse: int, begin: datetime, shift: timedelta = timedelta()
    ) -> Iterator[Span]:
        """When a charging point is broken, one after the other."""
        chance = random.Random(f"{self.seed}-fault-{station}-{evse}")  # noqa: S311
        at = self._yesterday(begin + shift)
        while rate := self.trouble.faults_per_day:
            at += timedelta(days=chance.expovariate(rate))
            begins = at
            at += timedelta(hours=self.trouble.fault_hours * chance.uniform(0.1, 1))
            if at - shift > begin:
                yield Span(begins - shift, at - shift)

    def silences(
        self, site: Site, begin: datetime, shift: timedelta = timedelta()
    ) -> Iterator[Span]:
        """When there is no signal at the site. All sites nearby lose it at the same time."""
        chance = random.Random(f"{self.seed}-signal")  # noqa: S311
        at, centres = self._yesterday(begin + shift), self.sites()
        if all(_km(site, centre) > self.trouble.lost_signal_km for centre in centres):
            return
        while rate := self.trouble.lost_signals_per_day:
            at += timedelta(days=chance.expovariate(rate))
            centre = chance.choice(centres)
            minutes = self.trouble.lost_signal_minutes * chance.uniform(0.1, 1)
            ends = at + timedelta(minutes=minutes)
            if ends - shift > begin and _km(site, centre) <= self.trouble.lost_signal_km:
                yield Span(at - shift, ends - shift)

    def _until_done(self, car: Car, kind: Kind) -> timedelta:
        car, minutes = copy(car), 0
        station = Settings(power_w=kind.kilowatts * 1000)
        while not car.is_done and minutes < LONGEST.total_seconds() / 60:
            car.charge(60, station.offer(car), dc=station.dc, outside_c=self.outside_c)
            minutes += 1
        return timedelta(minutes=minutes)


def _visits(
    city: City, site: Site, station: str, evse: int, *, begin: datetime, shift: timedelta
) -> Iterator[Visit]:
    if van := site.vans.get((station, evse)):
        return city.van_visits(van, begin, shift)
    return city.visits(site.kind, station, evse, begin, shift, site.guests)


def _km(one: Site, other: Site) -> float:
    """Good enough within a city."""
    north = one.latitude - other.latitude
    east = (one.longitude - other.longitude) * math.cos(math.radians(one.latitude))
    return 111.2 * math.hypot(north, east)


def read(path: Path) -> City:
    """Raises ValueError, which says what is wrong with the file."""
    try:
        with path.open("rb") as file:
            told: dict[str, Any] = tomllib.load(file)
        places = [Place(**place) for place in told.pop("place", [])]
        told["trouble"] = Trouble(**told.get("trouble", {}))
        told["price_lists"] = told.pop("price_list", [])
        told |= {"places": places, "timezone": ZoneInfo(told["timezone"])}
        city = City(**told)
    except OSError as error:
        raise ValueError(f"{path} can't be read: {error.strerror}") from error
    except ZoneInfoNotFoundError as error:
        raise ValueError(f"{path}: {error.args[0]}") from error
    except KeyError as error:
        raise ValueError(f"{path}: {error.args[0]} is missing") from error
    except TypeError as error:
        # Python's words name the key that is missing or unknown.
        raise ValueError(f"{path}: {str(error).partition('() ')[2] or error}") from error
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"{path}: {error}") from error
    if not places:
        raise ValueError(f"{path} has no [[place]]")
    if city.drivers < 1:
        raise ValueError(f"{path}: drivers has to be 1 or more")
    names = [one.get("name") for one in city.price_lists]
    if None in names or len(set(names)) < len(names):
        raise ValueError(f"{path}: every price_list needs a name of its own")
    for place in places:
        if place.kind not in KINDS:
            raise ValueError(f"{path}: kind of {place.name} has to be one of {', '.join(KINDS)}")
        if (place.stay_hours is None) != (place.stay_kwh is None):
            raise ValueError(f"{path}: {place.name} needs both stay_hours and stay_kwh, or neither")
        if (place.battery_kwh is None) != (place.battery_kw is None):
            raise ValueError(f"{path}: {place.name} needs both battery_kwh and battery_kw")
        if place.battery_kwh and not place.grid:
            raise ValueError(f"{path}: {place.name} needs grid to have a battery")
        if place.vans and place.kind != "depot":
            raise ValueError(f"{path}: {place.name} has to be a depot to have vans")
        if place.solar_kw and not (place.grid and place.building):
            raise ValueError(f"{path}: {place.name} needs grid and building to have solar_kw")
        if not 0 <= place.guests <= 1:
            raise ValueError(f"{path}: guests of {place.name} has to be a share from 0 to 1")
        if place.guests and not names:
            raise ValueError(f"{path}: guests of {place.name} can only pay with a price_list")
        if place.price_list and place.price_list not in names:
            raise ValueError(f"{path}: {place.name} has a price_list that isn't there")
    if len({place.name for place in places}) < len(places):
        raise ValueError(f"{path}: two places have the same name")
    return city


@dataclass(frozen=True)
class Added:
    """What a station needs to connect, and since when nothing is known of it."""

    id: str
    password: str
    free_since: datetime | None = None
    last_session: str | None = None
    # In the address of its pages for guests.
    guest_code: str = ""


async def live(
    address: str,
    city: City,
    sites: list[Site],
    added: dict[str, Added],
    versions: list[type[Talk]],
    *,
    until: asyncio.Event,
    shift: timedelta = timedelta(),
    per_second: float = 100,
    meter_seconds: float = 60,
    patience: float = 30,
    record: bool = False,
    cut: Mapping[str, Span] | None = None,
    watch: Callable[[Sequence[Station]], Coroutine[Any, Any, None]] | None = None,
    # What a guest does to pay, by the code of the station and the charging point.
    pay: Callable[[str, int], Awaitable[bool]] | None = None,
) -> list[Station]:
    """Runs the sites. In the end the cars leave, and the server hears of it.

    The last reports may take as many seconds as there is patience. Stations that are cut have no
    connection for that time, whatever the scenario says. `watch` looks at them all the while.
    """
    begin = datetime.now(UTC)
    stations = [
        Station(
            identity,
            Settings(
                points=site.points,
                power_w=site.kind.kilowatts * 1000,
                outside_c=city.outside_c,
                meter_seconds=meter_seconds,
                lost_answers=city.trouble.lost_answers,
                wrong_clock=city.trouble.wrong_clocks,
                record=record,
            ),
            versions[number % len(versions)],
            random.Random(f"{city.seed}-{identity}"),  # noqa: S311
            visits=partial(_visits, city, site, identity, begin=begin, shift=shift),
            faults=partial(city.faults, identity, begin=begin, shift=shift),
            silences=merge(
                city.silences(site, begin, shift),
                [cut[identity]] if cut and identity in cut else [],
                key=attrgetter("begins"),
            ),
            free_since=added[identity].free_since,
            pay=partial(pay, added[identity].guest_code) if pay else None,
        )
        for number, (site, identity) in enumerate(
            (site, identity) for site in sites for identity in site.stations
        )
    ]
    running: list[asyncio.Task[Any]] = []
    watching = asyncio.create_task(watch(stations)) if watch else None
    ending = asyncio.create_task(until.wait())
    started = time.perf_counter()
    try:
        for number, station in enumerate(stations, 1):
            if until.is_set():
                break
            password = added[station.identity].password
            running.append(asyncio.create_task(station.run(address, password)))
            await asyncio.sleep(max(0, started + number / per_second - time.perf_counter()))
        await asyncio.wait([ending, *running], return_when=asyncio.FIRST_COMPLETED)
        for task in running:
            if task.done():
                task.result()
        try:
            async with asyncio.timeout(patience):
                await asyncio.gather(
                    *(station.come_to_rest() for station in stations[: len(running)])
                )
        except TimeoutError:
            log.error("The server did not take every last report within %.0f s.", patience)
    finally:
        extra = [ending, *([watching] if watching else [])]
        for task in (*extra, *running):
            task.cancel()
        await asyncio.gather(*extra, *running, return_exceptions=True)
    return stations
