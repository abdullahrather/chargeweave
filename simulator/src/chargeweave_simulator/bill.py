"""The simulator's own bill for a session, to compare with the server's.

It goes by what the station's meter really said, and shares no code with the server. It asks only
for the prices.
"""

from collections import defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from itertools import pairwise
from typing import Any
from zoneinfo import ZoneInfo

GERMANY = ZoneInfo("Europe/Berlin")
MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)


@dataclass(frozen=True)
class Stretch:
    """Within one quarter of an hour, between two readings."""

    begins: datetime
    ends: datetime
    wh: Fraction
    charging: bool


def bill(readings: Sequence[tuple[datetime, int]], prices: dict[str, Any]) -> dict[int, int]:
    """In hundredths, by the place of the price in the list. Readings are the meter's, in Wh, from
    the start of the session to its end."""
    owed: defaultdict[int, Fraction] = defaultdict(Fraction)
    start = _place(prices, "start", readings[0][0])
    if start is not None:
        owed[start] = Fraction(1)
    free = timedelta(minutes=prices["idle_free_minutes"])
    for one in _stretches(readings):
        length = one.ends - one.begins
        paid = {"energy": one.wh / 1000}
        if one.charging:
            paid["charging"] = Fraction(
                length // timedelta.resolution, HOUR // timedelta.resolution
            )
        else:
            left = max(free - length, timedelta())
            standing = length - (free - left)
            free = left
            paid["idle"] = Fraction(standing // timedelta.resolution, HOUR // timedelta.resolution)
        for kind, quantity in paid.items():
            place = _place(prices, kind, one.begins)
            if place is not None and quantity:
                owed[place] += quantity
    return {
        place: _cents(quantity * Fraction(prices["parts"][place]["price"]))
        for place, quantity in sorted(owed.items())
    }


def _stretches(readings: Sequence[tuple[datetime, int]]) -> Iterator[Stretch]:
    pairs = [
        (at, wh, then, then_wh) for (at, wh), (then, then_wh) in pairwise(readings) if then > at
    ]
    # 100 W for an hour are 100 Wh.
    charging = [(then_wh - wh) * HOUR >= 100 * (then - at) for at, wh, then, then_wh in pairs]
    # A pause of less than five minutes is none, if the car charges after it.
    first = 0
    for number, does in enumerate(charging):
        if does:
            if pairs[number][0] - pairs[first][0] < 5 * MINUTE:
                charging[first:number] = [True] * (number - first)
            first = number + 1
    for (at, wh, then, then_wh), does in zip(pairs, charging, strict=True):
        edge = at
        while edge < then:
            quarter = 15 * MINUTE - (edge - datetime.min.replace(tzinfo=UTC)) % (15 * MINUTE)
            following = min(edge + quarter, then)
            share = Fraction(
                (following - edge) // timedelta.resolution, (then - at) // timedelta.resolution
            )
            yield Stretch(edge, following, (then_wh - wh) * share, does)
            edge = following


def _place(prices: dict[str, Any], kind: str, at: datetime) -> int | None:
    here = at.astimezone(GERMANY)
    for number, part in enumerate(prices["parts"]):
        if part["kind"] == kind and _counts(part["times"], here):
            return number
    return None


def _counts(times: dict[str, Any], here: datetime) -> bool:
    weekdays = times.get("weekdays")
    if weekdays is not None and here.weekday() not in weekdays:
        return False
    if times.get("from_time"):
        since, until = (time.fromisoformat(times[name]) for name in ("from_time", "until_time"))
        now = here.time()
        # Over midnight, everything counts but the time between the end and the start.
        if since < until and not since <= now < until:
            return False
        if since > until and until <= now < since:
            return False
    if times.get("from_day"):
        first, last = (
            (times[name]["month"], times[name]["day"]) for name in ("from_day", "until_day")
        )
        today = (here.month, here.day)
        if first <= last and not first <= today <= last:
            return False
        if first > last and last < today < first:
            return False
    return True


def _cents(amount: Fraction) -> int:
    exact = Decimal(amount.numerator) * 100 / Decimal(amount.denominator)
    return int(exact.quantize(Decimal(1), ROUND_HALF_UP))


@dataclass(frozen=True)
class Compared:
    # In hundredths of the currency. Without the time standing there, if that wasn't compared.
    mine: int
    currency: str
    # Load management let the car have nothing for a time, which only the server knows.
    was_held: bool
    differences: list[str]


def compare_cost(
    readings: Sequence[tuple[datetime, int]],
    costs: dict[str, Any],
    booked: list[dict[str, Any]],
    was_held: bool,
) -> Compared:
    result = costs["results"][0]
    prices = result["prices"]
    kinds = [part["kind"] for part in prices["parts"]]
    left_out = {"idle"} if was_held else set()
    mine = {
        place: amount
        for place, amount in bill(readings, prices).items()
        if kinds[place] not in left_out
    }
    theirs = {
        line["part"]: line["amount"] for line in result["lines"] if line["kind"] not in left_out
    }
    differences = [
        f"price {place + 1} comes to {mine.get(place, 0)} cents, but the server says "
        f"{theirs.get(place, 0)}"
        for place in sorted(mine.keys() | theirs.keys())
        if mine.get(place, 0) != theirs.get(place, 0)
    ]
    # What was paid is booked there, too.
    in_ledger = sum(one["total"] for one in booked if one["kind"] == "session")
    if in_ledger != result["total"]:
        differences.append(f"it costs {result['total']} cents, but {in_ledger} are booked")
    return Compared(sum(mine.values()), result["currency"], was_held, differences)
