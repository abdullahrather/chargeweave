"""Batteries at the sites, and their controllers: they do what the server says."""

import asyncio
import random
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from chargeweave_simulator.building import REPORTS_EVERY, Meter
from chargeweave_simulator.city import Site

# The share that gets through when it is charged, and again when it gives power.
THROUGH = 0.95
VOLTS = 230


@dataclass
class Battery:
    kwh: float
    kw: float
    # Between 0 and 1.
    full: float = 0.5
    # What it was told, and until when, by the clock of `time`.
    order: int = 0
    until: float = 0
    # What it takes right now. Below zero when it gives power.
    watts: float = 0
    # The kWh that it took and gave.
    took: float = 0
    gave: float = 0
    _at: float = field(default_factory=time.monotonic)

    @property
    def amps(self) -> float:
        """On each phase."""
        return self.watts / VOLTS / 3

    def go_on(self, now: float, used: float) -> None:
        """Until now it did the same. From now on it follows its order, but gives no more than the
        `used` watts, so that nothing is fed into the grid."""
        kwh = self.watts * (now - self._at) / 3_600_000
        self._at = now
        self.took += max(kwh, 0)
        self.gave += max(-kwh, 0)
        inside = kwh * THROUGH if kwh > 0 else kwh / THROUGH
        self.full = min(max(self.full + inside / self.kwh, 0), 1)
        watts = float(self.order) if now < self.until else 0.0
        watts = min(max(watts, -self.kw * 1000, -max(used, 0)), self.kw * 1000)
        if (watts > 0 and self.full >= 1) or (watts < 0 and self.full <= 0):
            watts = 0
        self.watts = watts

    def hear(self, watts: int, seconds: int, now: float) -> None:
        self.order, self.until = watts, now + seconds


def add_batteries(sites: Sequence[Site], seed: int) -> dict[str, Battery]:
    """By the name of the site. Each is as full as chance has it."""
    return {
        site.name: Battery(
            site.battery[0],
            site.battery[1],
            random.Random(f"{seed}-battery-{site.name}").uniform(0.2, 0.8),  # noqa: S311
        )
        for site in sites
        if site.battery
    }


async def run(
    battery: Battery, controller: Meter, used: Callable[[], float], lost_answers: float
) -> None:
    """Until it is cancelled."""
    # Not all at the same moment.
    report_at = time.monotonic() + random.uniform(0, REPORTS_EVERY)  # noqa: S311
    while True:
        now = time.monotonic()
        battery.go_on(now, used())
        if now >= report_at:
            report_at = now + REPORTS_EVERY
            body = {"percent": round(battery.full * 100, 1), "watts": round(battery.watts)}
            try:
                answer = await asyncio.to_thread(controller.send, body)
            except OSError:
                answer = None
            if answer and random.random() >= lost_answers:  # noqa: S311
                battery.hear(answer["watts"], answer["seconds"], time.monotonic())
        await asyncio.sleep(1)


async def run_all(
    batteries: Mapping[str, Battery],
    controllers: Mapping[str, Meter],
    used: Callable[[str], float],
    lost_answers: float,
) -> None:
    async with asyncio.TaskGroup() as group:
        for name, battery in batteries.items():
            if controller := controllers.get(name):
                group.create_task(run(battery, controller, lambda n=name: used(n), lost_answers))  # type: ignore[misc]
