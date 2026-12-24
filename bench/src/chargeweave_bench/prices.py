"""What a kWh costs at the exchange, for every quarter of an hour.

German day-ahead prices as published by the Bundesnetzagentur on SMARD.de under CC BY 4.0.
`python -m chargeweave_bench.prices` fetches those of the weeks that are compared.
"""

import csv
import json
import urllib.request
from datetime import UTC, date, datetime, timedelta
from importlib.resources import files
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from chargeweave.prices import expected, midnight, quarter

HERE = ZoneInfo("Europe/Berlin")
FILE = Path(str(files("chargeweave_bench") / "data" / "prices.csv"))
SOURCE = "https://www.smard.de/app/chart_data/4169/DE"
# The Mondays of the weeks. Those for tuning were never looked at to judge, and the other way round.
TUNING = [date(2026, 2, 2), date(2026, 5, 4), date(2026, 8, 3), date(2026, 11, 2)]
JUDGED = [date(2026, 1, 19), date(2026, 4, 20), date(2026, 7, 20), date(2026, 10, 19)]
# Tomorrow's prices are known from this hour on.
PUBLISHED = 13


class Prices:
    """In euros for a kWh."""

    def __init__(self, known: dict[datetime, float]) -> None:
        self._known = known
        # What was published until some midnight.
        self._published: dict[datetime, dict[datetime, float]] = {}

    @classmethod
    def read(cls) -> Prices:
        with FILE.open(newline="") as file:
            return cls(
                {
                    datetime.fromisoformat(at): float(euros_per_mwh) / 1000
                    for at, euros_per_mwh in csv.reader(file)
                }
            )

    def at(self, at: datetime) -> float:
        return self._known[quarter(at)]

    def expected(self, now: datetime, slots: int) -> list[float]:
        """What the server's planner would know and guess at this moment."""
        until = midnight(now, 2 if now.astimezone(HERE).hour >= PUBLISHED else 1)
        if until not in self._published:
            self._published[until] = {at: euros for at, euros in self._known.items() if at < until}
        return expected(self._published[until], now, slots)


def fetch() -> None:
    """The weeks, the eight days before them for guesses, and two after for cars still there."""
    rows: dict[datetime, float] = {}
    for start in _get(f"{SOURCE}/index_quarterhour.json")["timestamps"]:
        begins = datetime.fromtimestamp(start / 1000, UTC).astimezone(HERE).date()
        near = [timedelta(days=-14) <= begins - week <= timedelta(days=7) for week in _WEEKS]
        if any(near):
            series = _get(f"{SOURCE}/4169_DE_quarterhour_{start}.json")["series"]
            rows |= {datetime.fromtimestamp(at / 1000, UTC): price for at, price in series}
    with FILE.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        for at, price in sorted(rows.items()):
            day = at.astimezone(HERE).date()
            if any(timedelta(days=-8) <= day - week < timedelta(days=9) for week in _WEEKS):
                writer.writerow([f"{at:%Y-%m-%dT%H:%MZ}", price])


_WEEKS = TUNING + JUDGED


def _get(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=30) as answer:  # noqa: S310  # always SMARD
        return json.load(answer)


if __name__ == "__main__":
    fetch()
