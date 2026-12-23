"""What sites take from the grid, added up from what every car really takes."""

import asyncio
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from chargeweave_simulator.city import Site
from chargeweave_simulator.station import Station

PHASES = ("L1", "L2", "L3")
# How the stations of a site are connected in turn, so that cars that use only one phase don't all
# take it from the same one.
ROTATIONS = ("L1L2L3", "L2L3L1", "L3L1L2")
# Amps, for what rounding does.
NEARLY = 0.1
# Seconds that the cars have to make room when the building takes more. Fuses bear that for longer.
SURGE = 30


@dataclass
class Grid:
    """Watches sites that have a limit, once all their stations have been told theirs."""

    watched: set[str] = field(default_factory=set)
    # The most that any phase carried, as a share of what it may.
    fullest: float = 0
    overloads: list[str] = field(default_factory=list)
    # The most seconds in a row that the cars at a site with a building needed to make room.
    surge: int = 0
    _seconds: Counter[tuple[str, str]] = field(default_factory=Counter)

    def __add__(self, other: Grid) -> Grid:
        return Grid(
            self.watched | other.watched,
            max(self.fullest, other.fullest),
            self.overloads + other.overloads,
            max(self.surge, other.surge),
        )

    async def watch(
        self,
        sites: Sequence[Site],
        building: Callable[[Site], Sequence[float]],
        stations: Sequence[Station],
    ) -> None:
        """Looks every second, until it is cancelled."""
        by_identity = {station.identity: station for station in stations}
        limited = [
            (site, [by_identity[identity] for identity in site.stations])
            for site in sites
            if site.grid_amps
        ]
        while True:
            for site, theirs in limited:
                self.look(site, theirs, building(site))
            await asyncio.sleep(1)

    def look(
        self, site: Site, stations: Sequence[Station], building: Sequence[float] = (0, 0, 0)
    ) -> None:
        if site.name not in self.watched:
            if not all(point.limits for station in stations for point in station.points):
                return
            self.watched.add(site.name)
        assert site.grid_amps  # noqa: S101
        for (phase, cars), others in zip(carried(stations).items(), building, strict=True):
            amps = cars + others
            place = (site.name, phase)
            self._seconds[place] = self._seconds[place] + 1 if amps > site.grid_amps + NEARLY else 0
            if site.building_amps and 0 < self._seconds[place] <= SURGE:
                self.surge = max(self.surge, self._seconds[place])
                continue
            self.fullest = max(self.fullest, amps / site.grid_amps)
            if amps > site.grid_amps + NEARLY:
                self.overloads.append(f"{site.name}: {amps:.1f} A on {phase} of {site.grid_amps}")


def carried(stations: Sequence[Station]) -> dict[str, float]:
    """The amps on each phase of the grid. The stations come in the order they are connected."""
    total = dict.fromkeys(PHASES, 0.0)
    for number, station in enumerate(stations):
        rotation = ROTATIONS[number % len(ROTATIONS)]
        for point in station.points:
            for index, amps in enumerate(station.amps(point)):
                total[rotation[2 * index : 2 * index + 2]] += amps
    return total
