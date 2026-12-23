"""Connects many stations to a Chargeweave server at once, and measures how fast it answers."""

import asyncio
import time
from collections import defaultdict
from statistics import quantiles
from typing import Any

from chargeweave_simulator.car import Car, Model
from chargeweave_simulator.station import Settings, Station, Talk

# So that no car is done before the test is.
ENDLESS = Model("Endless", 1e9, 11_000, ((0, 11_000), (100, 11_000)))


async def load(
    address: str,
    stations: list[dict[str, Any]],
    versions: list[type[Talk]],
    *,
    card: str,
    per_second: float,
    charging: float,
    seconds: float,
    settings: Settings,
) -> str:
    """Runs the stations and returns a report."""
    answers: dict[str, list[float]] = defaultdict(list)
    settings.answered = lambda action, took: answers[action].append(took)
    lag = 0.0

    async def watch() -> None:
        """How late this program itself is: its delays are in the measured times too."""
        nonlocal lag
        while True:
            started = time.perf_counter()
            await asyncio.sleep(0.1)
            lag = max(lag, time.perf_counter() - started - 0.1)

    running = [asyncio.create_task(watch())]
    lines = []
    started = time.perf_counter()
    try:
        for number, added in enumerate(stations):
            station = Station(added["identity"], settings, versions[number % len(versions)])
            if number < charging * len(stations):
                station.plug_in(1, Car(ENDLESS, soc=10))
                station.start(1, card)
            running.append(asyncio.create_task(station.run(address, added["password"])))
            await asyncio.sleep(max(0, started + number / per_second - time.perf_counter()))
        while len(answers["BootNotification"]) < len(stations):
            if time.perf_counter() - started > len(stations) / per_second + 120:
                break
            await asyncio.sleep(0.5)
        took = time.perf_counter() - started
        lines += [
            f"{len(answers['BootNotification'])} of {len(stations)} stations connected "
            f"in {took:.0f} s. While they did:",
            _table(answers),
            f"This program was at most {lag * 1000:.0f} ms late.",
            "",
        ]
        answers.clear()
        lag = 0
        await asyncio.sleep(seconds)
        messages = sum(len(times) for times in answers.values())
        lines += [
            f"Then, for {seconds:.0f} s, {messages / seconds:.0f} messages a second. "
            f"Stations that had to connect again: {len(answers.get('BootNotification', []))}",
            _table(answers),
            f"This program was at most {lag * 1000:.0f} ms late.",
        ]
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
    return "\n".join(lines)


def _table(answers: dict[str, list[float]]) -> str:
    lines = [
        "| Message | Count | Half within | 95 % within | 99 % within | Slowest |",
        "|---|---|---|---|---|---|",
    ]
    for action, times in sorted(answers.items()):
        if len(times) > 1:
            cuts = quantiles(times, n=100, method="inclusive")
            shown = [cuts[49], cuts[94], cuts[98], max(times)]
            row = " | ".join(f"{value * 1000:.0f} ms" for value in shown)
            lines.append(f"| {action} | {len(times)} | {row} |")
    return "\n".join(lines)
