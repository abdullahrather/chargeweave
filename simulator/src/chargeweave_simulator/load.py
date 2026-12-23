"""Connects many stations to a Chargeweave server at once, and measures how fast it answers."""

import asyncio
import json
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from statistics import quantiles
from typing import Any

from chargeweave_simulator.car import Car
from chargeweave_simulator.station import Settings, Station, Talk


class Api:
    """The few calls the test needs to add its stations and to remove them again."""

    def __init__(self, url: str, email: str, password: str, organisation: str) -> None:
        self._url = url.rstrip("/")
        self._headers = {"Content-Type": "application/json"}
        token = self._call("POST", "/auth/sign-in", {"email": email, "password": password})["token"]
        self._headers["Authorization"] = f"Bearer {token}"
        self._base = f"/organisations/{organisation}"
        self.card = f"LOAD-{int(time.time())}"
        self._card_id: str | None = None

    def add(self, count: int) -> tuple[str, list[dict[str, Any]]]:
        site = self._call("POST", f"{self._base}/sites", {"name": "Load test", "address": "-"})
        path = f"{self._base}/sites/{site['id']}/stations"
        run = self.card.lower()

        def add_one(number: int) -> dict[str, Any]:
            name = f"{run}-{number}"
            return dict(self._call("POST", path, {"name": name, "identity": name}))

        try:
            card = {"number": self.card, "label": "Load test"}
            self._card_id = self._call("POST", f"{self._base}/cards", card)["id"]
            with ThreadPoolExecutor(20) as pool:
                return site["id"], list(pool.map(add_one, range(count)))
        except BaseException:
            self.remove(site["id"])
            raise

    def remove(self, site: str) -> None:
        stations = self._call("GET", f"{self._base}/stations?site_id={site}")
        with ThreadPoolExecutor(20) as pool:
            paths = [f"{self._base}/stations/{station['id']}" for station in stations]
            list(pool.map(lambda path: self._call("DELETE", path), paths))
        self._call("DELETE", f"{self._base}/sites/{site}")
        if self._card_id:
            self._call("DELETE", f"{self._base}/cards/{self._card_id}")

    def _call(self, method: str, path: str, body: Any = None) -> Any:
        request = urllib.request.Request(  # noqa: S310  # the address is the user's own
            self._url + path,
            None if body is None else json.dumps(body).encode(),
            self._headers,
            method=method,
        )
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            answer = response.read()
        return json.loads(answer) if answer else None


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
                station.plug_in(1, Car(battery_wh=1e9, soc=10, max_w=11_000))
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
