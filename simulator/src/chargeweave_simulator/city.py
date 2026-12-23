"""A city: its places, and when cars come to them.

Everything follows from the scenario and its seed, so the same scenario is always the same city.
"""

import asyncio
import contextlib
import math
import random
import time
import tomllib
from collections.abc import Iterator, Sequence
from copy import copy
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from chargeweave_simulator.car import MODELS, VAN, Car, Line, Model, height
from chargeweave_simulator.station import Settings, Station, Talk, Visit

SCENARIO = Path(__file__).with_name("hannover.toml")
# Nobody stays longer than this.
LONGEST = timedelta(hours=16)
# How many seconds the last reports may take.
PATIENCE = 30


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


@dataclass(frozen=True)
class City:
    prefix: str
    seed: int
    timezone: ZoneInfo
    outside_c: float
    drivers: int
    places: list[Place]

    @property
    def cards(self) -> list[str]:
        return [f"{self.prefix}-CARD-{number}" for number in range(1, self.drivers + 1)]

    def sites(self, size: int = 1) -> list[Site]:
        """The larger city has the smaller one's sites, and more of them."""
        found = []
        for index, place in enumerate(self.places, 1):
            chance = random.Random(f"{self.seed}-{place.name}")  # noqa: S311
            for number in range(1, place.sites * size + 1):
                km = place.within_km * math.sqrt(chance.random())
                direction = chance.uniform(0, 2 * math.pi)
                latitude = place.latitude + km * math.cos(direction) / 111.2
                east = 111.2 * math.cos(math.radians(place.latitude))
                found.append(
                    Site(
                        f"{place.name} {number}",
                        KINDS[place.kind],
                        place.address,
                        round(latitude, 5),
                        round(place.longitude + km * math.sin(direction) / east, 5),
                        [
                            f"{self.prefix}-{index}-{number}-{station}"
                            for station in range(1, place.stations + 1)
                        ],
                        place.points,
                    )
                )
        return found

    def visits(
        self, kind: Kind, station: str, evse: int, begin: datetime, shift: timedelta = timedelta()
    ) -> Iterator[Visit]:
        """The cars that come to a charging point, one after the other, without an end.

        They come as if it were later by the shift. The first may have come before the beginning.
        """
        chance = random.Random(f"{self.seed}-{station}-{evse}")  # noqa: S311
        most = max(cars for line in (kind.workdays, kind.weekends) for _, cars in line)
        # From the same moment for a whole day, so that starting again finds the same cars.
        today = (begin + shift).astimezone(self.timezone).replace(hour=0, minute=0, second=0)
        at = (today.replace(microsecond=0) - timedelta(days=1)).astimezone(UTC)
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
            arrives, at = at, at + stays
            if at - shift > begin:
                yield Visit(arrives - shift, at - shift, car, card)

    def _until_done(self, car: Car, kind: Kind) -> timedelta:
        car, minutes = copy(car), 0
        while not car.is_done and minutes < LONGEST.total_seconds() / 60:
            offered = kind.kilowatts * 1000
            car.charge(60, offered, dc=Settings(power_w=offered).dc, outside_c=self.outside_c)
            minutes += 1
        return timedelta(minutes=minutes)


def read(path: Path) -> City:
    """Raises ValueError, which says what is wrong with the file."""
    try:
        with path.open("rb") as file:
            told: dict[str, Any] = tomllib.load(file)
        places = [Place(**place) for place in told.pop("place", [])]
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
    for place in places:
        if place.kind not in KINDS:
            raise ValueError(f"{path}: kind of {place.name} has to be one of {', '.join(KINDS)}")
    if len({place.name for place in places}) < len(places):
        raise ValueError(f"{path}: two places have the same name")
    return city


@dataclass(frozen=True)
class Added:
    """What a station needs to connect, and since when nothing is known of it."""

    password: str
    free_since: datetime | None = None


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
) -> None:
    """Runs the city. In the end the cars leave, and the server hears of it."""
    begin = datetime.now(UTC)
    stations = [
        Station(
            identity,
            Settings(
                points=site.points,
                power_w=site.kind.kilowatts * 1000,
                outside_c=city.outside_c,
                meter_seconds=meter_seconds,
            ),
            versions[number % len(versions)],
            random.Random(f"{city.seed}-{identity}"),  # noqa: S311
            visits=partial(city.visits, site.kind, identity, begin=begin, shift=shift),
            free_since=added[identity].free_since,
        )
        for number, (site, identity) in enumerate(
            (site, identity) for site in sites for identity in site.stations
        )
    ]
    running: list[asyncio.Task[Any]] = []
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
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(PATIENCE):
                await asyncio.gather(
                    *(station.come_to_rest() for station in stations[: len(running)])
                )
    finally:
        for task in (ending, *running):
            task.cancel()
        await asyncio.gather(ending, *running, return_exceptions=True)
