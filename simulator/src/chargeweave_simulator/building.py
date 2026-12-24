"""What the building at a site takes besides its charging stations, and its meter."""

import asyncio
import json
import random
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from chargeweave_simulator.city import City, Site
from chargeweave_simulator.sun import roof

# Something is switched on or off this often, all at once.
SWITCHED = timedelta(minutes=3)
REPORTS_EVERY = 10.0


@dataclass(frozen=True)
class Meter:
    """Where it reports to, and its key."""

    url: str
    key: str

    def report(self, amps: Sequence[float]) -> None:
        self.send({"amps": amps})

    def send(self, body: Any) -> Any:
        request = urllib.request.Request(  # noqa: S310  # the address is the user's own
            self.url,
            json.dumps(body).encode(),
            {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"},
        )
        with urllib.request.urlopen(request, timeout=REPORTS_EVERY) as heard:  # noqa: S310
            answer = heard.read()
        return json.loads(answer) if answer else None


def taken(city: City, site: Site, at: datetime) -> list[float]:
    """The amps on L1, L2 and L3. More by day, and never more than the building can take."""
    if not site.building_amps:
        return [0, 0, 0]
    name = f"{city.seed}-building-{site.name}"
    # Not in all buildings at the same moment.
    turn = random.Random(name).random()  # noqa: S311
    slot = int(at.timestamp() / SWITCHED.total_seconds() + turn)
    chance = random.Random(f"{name}-{slot}")  # noqa: S311
    most = (
        site.building_amps
        if 6 <= at.astimezone(city.timezone).hour < 21
        else 0.3 * site.building_amps
    )
    return [round(most * chance.uniform(0.1, 1), 1) for _ in range(3)]


def measured(city: City, site: Site, at: datetime) -> list[float]:
    """What the meter says: below zero when the roof gives more than the building takes."""
    given = roof(city, site, at)
    return [round(amps - given, 1) for amps in taken(city, site, at)]


async def report(city: City, site: Site, meter: Meter, shift: timedelta, unheard: set[str]) -> None:
    """Until it is cancelled. What doesn't get through is gone: the next reading counts.

    `unheard` are the sites whose last reading didn't get through.
    """
    # Not all at the same moment.
    await asyncio.sleep(random.uniform(0, REPORTS_EVERY))  # noqa: S311
    while True:
        try:
            amps = measured(city, site, datetime.now(UTC) + shift)
            await asyncio.to_thread(meter.report, amps)
            unheard.discard(site.name)
        except OSError:
            unheard.add(site.name)
        await asyncio.sleep(REPORTS_EVERY)


async def report_all(
    city: City,
    sites: Sequence[Site],
    meters: Mapping[str, Meter],
    shift: timedelta,
    unheard: set[str],
) -> None:
    async with asyncio.TaskGroup() as group:
        for site in sites:
            if meter := meters.get(site.name):
                group.create_task(report(city, site, meter, shift, unheard))
