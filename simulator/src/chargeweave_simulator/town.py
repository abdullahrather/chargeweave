"""Runs a city in as many processes as it needs, since one can't keep up with thousands."""

import asyncio
import logging
import math
import multiprocessing
import os
import signal
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import reduce
from multiprocessing.synchronize import Event
from operator import add

from chargeweave_simulator.api import Api, Keys
from chargeweave_simulator.battery import VOLTS, add_batteries, run_all
from chargeweave_simulator.building import measured, report_all
from chargeweave_simulator.check import PATIENCE, Known, Result, compare_all
from chargeweave_simulator.city import Added, City, Site, live
from chargeweave_simulator.grid import Grid, carried
from chargeweave_simulator.guest import Phones
from chargeweave_simulator.station import Span, Station, Talk

STATIONS_PER_PROCESS = 700


@dataclass(frozen=True)
class Town:
    address: str
    city: City
    added: dict[str, Added]
    keys: Keys
    versions: list[type[Talk]]
    shift: timedelta
    per_second: float
    meter_seconds: float
    # Stations that lose their connection, besides what the scenario brings.
    cut: dict[str, Span]
    # What guests pay through. None if there are none.
    phones: Phones | None
    # To compare what happened with what the server knows.
    api: Api | None


def run(town: Town, sites: list[Site], seconds: float | None) -> Result | None:
    """Until the time is over or somebody ends it."""
    needed = -(-len(town.added) // STATIONS_PER_PROCESS)
    processes = min(needed, len(sites), os.cpu_count() or 1)
    end = multiprocessing.Event()
    with (
        ProcessPoolExecutor(processes, initializer=_begin, initargs=(end,)) as pool,
        _signals() as heard,
    ):
        parts = [
            pool.submit(_run_part, town, sites[number::processes], processes)
            for number in range(processes)
        ]
        try:
            # A part that fails ends all of them.
            for part in parts:
                part.add_done_callback(lambda _: end.set())
            wait(end, heard, seconds)
        finally:
            end.set()
        results = [part.result() for part in parts]
    return reduce(add, filter(None, results)) if town.api else None


def wait(end: Event, heard: list[int], seconds: float | None) -> None:
    """Until the time is over, a signal is heard or the event is set.

    It looks now and then, because a signal can't set an event that its own process waits for: that
    would wait for itself.
    """
    over = math.inf if seconds is None else time.monotonic() + seconds
    while not heard and not end.is_set() and (left := over - time.monotonic()) > 0:
        time.sleep(min(left, 0.2))


@contextmanager
def _signals() -> Iterator[list[int]]:
    """Those that ask the program to end, as they come."""
    heard: list[int] = []
    before = {
        number: signal.signal(number, lambda number, _: heard.append(number))
        for number in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        yield heard
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


# In the other processes

_end: Event


def _begin(end: Event) -> None:
    global _end
    _end = end
    # Lost connections are part of the life here.
    logging.getLogger("chargeweave_simulator").setLevel(logging.ERROR)
    # Ctrl+C reaches every process. Only the first one listens, and tells the others.
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _run_part(town: Town, sites: list[Site], parts: int) -> Result | None:
    grid = Grid()
    stations = asyncio.run(_live(town, sites, parts, grid))
    if not town.api:
        return None
    known = [town.added[station.identity] for station in stations]
    compared = compare_all(town.api, stations, [Known(one.id, one.last_session) for one in known])
    return replace(compared, grid=grid)


async def _live(town: Town, sites: list[Site], parts: int, grid: Grid) -> list[Station]:
    until = asyncio.Event()
    watching = asyncio.create_task(_watch(until))
    metering = asyncio.create_task(
        report_all(town.city, sites, town.keys.meters, town.shift, grid.unheard)
    )

    batteries = add_batteries(sites, town.city.seed)

    def building(site: Site) -> list[float]:
        """With its battery."""
        amps = measured(town.city, site, datetime.now(UTC) + town.shift)
        more = batteries[site.name].amps if site.name in batteries else 0
        return [one + more for one in amps]

    async def attend(stations: Sequence[Station]) -> None:
        by_identity = {station.identity: station for station in stations}
        with_battery = {site.name: site for site in sites if site.battery}

        def used(name: str) -> float:
            """The watts that the building and the cars take."""
            site = with_battery[name]
            cars = carried([by_identity[identity] for identity in site.stations])
            building = measured(town.city, site, datetime.now(UTC) + town.shift)
            return VOLTS * (sum(cars.values()) + sum(building))

        async with asyncio.TaskGroup() as group:
            lost = town.city.trouble.lost_answers
            group.create_task(run_all(batteries, town.keys.batteries, used, lost))
            if town.api:
                group.create_task(grid.watch(sites, building, stations))

    try:
        return await live(
            town.address,
            town.city,
            sites,
            town.added,
            town.versions,
            until=until,
            shift=town.shift,
            per_second=town.per_second / parts,
            meter_seconds=town.meter_seconds,
            patience=PATIENCE if town.api else 30,
            record=town.api is not None,
            cut=town.cut,
            watch=attend,
            pay=town.phones.pay if town.phones else None,
        )
    finally:
        watching.cancel()
        metering.cancel()


async def _watch(until: asyncio.Event) -> None:
    """Ends when the first process says so, or isn't there any more."""
    parent = multiprocessing.parent_process()
    while not _end.is_set() and parent and parent.is_alive():  # noqa: ASYNC110
        await asyncio.sleep(0.5)
    until.set()
