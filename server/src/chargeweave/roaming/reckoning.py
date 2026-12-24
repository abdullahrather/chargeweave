"""Works out again what a partner's bill has to come to, from the prices and times that are in it.

Plain functions without a database. A bill is only called wrong when it surely is: what can't be
known from here, such as whether the car took more than 32 A, gives no result instead.
https://github.com/ocpi/ocpi, "Tariffs" and "CDRs"
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from math import ceil
from typing import Literal
from zoneinfo import ZoneInfo

from chargeweave.pricing import HOUR, ratio
from chargeweave.roaming.theirs import (
    Bill,
    Dimension,
    Period,
    Price,
    PriceComponent,
    Restrictions,
    Tariff,
)

WEEKDAYS = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")
CENT = Fraction(1, 100)
# Volumes and prices have four decimals.
FINEST = Fraction(1, 10_000)
TICK = timedelta(microseconds=1)
# Of a step in OCPI: a second or a watt-hour.
STEPS = {"ENERGY": 1000, "TIME": 3600, "PARKING_TIME": 3600}


type Why = Literal[
    "currency",  # the prices are in another one
    "limits",  # several prices with a least or a most
    "no_prices",
    "period",  # the price changes within one
    "power",  # the price depends on it
    "reservation",
    "tax",  # the prices are with it, and it isn't said how high it is
    "time_zone",  # it isn't known, and the price depends on it
    "which_prices",  # there are several, and it isn't said which count
]


class CannotTell(Exception):
    """The bill may be right or wrong."""

    def __init__(self, why: Why) -> None:
        super().__init__(why)
        self.why = why


@dataclass
class Item:
    """So much of something at one price."""

    component: PriceComponent
    volume: Fraction


@dataclass(frozen=True)
class Reckoned:
    net: Fraction
    gross: Fraction
    # Within this, partners may have rounded in another way.
    slack: Fraction


@dataclass(frozen=True)
class _Moment:
    """What the restrictions of a price are about. `ends`: just before it, not from then on."""

    here: datetime | None
    kwh: Fraction
    seconds: Fraction
    ends: bool = False


@dataclass
class _Found:
    items: dict[str, list[Item]] = field(default_factory=dict)

    def add(self, name: str, component: PriceComponent, volume: Fraction) -> None:
        self.items.setdefault(name, []).append(Item(component, volume))


def reckon(bill: Bill, zone: ZoneInfo | None) -> Reckoned:
    """`zone` is that of the location, if we know it."""
    if not bill.tariffs and not bill.total_cost.excl_vat:
        return Reckoned(Fraction(), Fraction(), CENT)
    if not bill.tariffs:
        raise CannotTell("no_prices")
    if any(tariff.currency != bill.currency for tariff in bill.tariffs):
        raise CannotTell("currency")
    if any(tariff.tax_unknown for tariff in bill.tariffs):
        raise CannotTell("tax")
    found = _Found()
    kwh = Fraction()
    periods = sorted(bill.charging_periods, key=lambda period: period.start_date_time)
    ends_at = [period.start_date_time for period in periods[1:]] + [bill.end_date_time]
    used: list[Tariff] = []
    for number, (period, ends) in enumerate(zip(periods, ends_at, strict=True)):
        tariff = _tariff_of(period, bill.tariffs)
        if tariff not in used:
            used.append(tariff)
        volumes = _volumes(period.dimensions)
        first = _moment(period.start_date_time, bill, zone, kwh)
        kwh += volumes.get("ENERGY", Fraction())
        last = _moment(max(ends, period.start_date_time), bill, zone, kwh, ends=True)
        if number == 0:
            flat = _component(tariff, "FLAT", first)
            if flat:
                found.add("FLAT", flat, Fraction(1))
        for name in STEPS:
            volume = volumes.get(name)
            if not volume:
                continue
            component = _component(tariff, name, first)
            if first.seconds < last.seconds and _component(tariff, name, last) != component:
                raise CannotTell("period")
            if component:
                found.add(name, component, volume)
    _round_up(found, len(periods))
    return _total(found, used)


def _tariff_of(period: Period, tariffs: Sequence[Tariff]) -> Tariff:
    if period.tariff_id is None and len(tariffs) == 1:
        return tariffs[0]
    for tariff in tariffs:
        if period.tariff_id and tariff.id.lower() == period.tariff_id.lower():
            return tariff
    raise CannotTell("which_prices")


def _volumes(dimensions: Sequence[Dimension]) -> dict[str, Fraction]:
    volumes: dict[str, Fraction] = {}
    for one in dimensions:
        volumes[one.type] = volumes.get(one.type, Fraction()) + Fraction(one.volume)
    if volumes.get("RESERVATION_TIME"):
        raise CannotTell("reservation")
    return volumes


def _moment(
    at: datetime, bill: Bill, zone: ZoneInfo | None, kwh: Fraction, *, ends: bool = False
) -> _Moment:
    here = (at - TICK if ends else at).astimezone(zone) if zone else None
    since = max(at - bill.start_date_time, timedelta())
    return _Moment(here, kwh, ratio(since, HOUR) * 3600, ends)


def _component(tariff: Tariff, name: str, at: _Moment) -> PriceComponent | None:
    """The first that counts then."""
    for element in tariff.elements:
        for component in element.price_components:
            if component.type == name and _counts(element.restrictions, at):
                return component
    return None


def _counts(when: Restrictions | None, at: _Moment) -> bool:
    if when is None:
        return True
    if when.reservation:
        return False
    if not (
        _within(at.kwh, when.min_kwh, when.max_kwh, ends=at.ends)
        and _within(at.seconds, when.min_duration, when.max_duration, ends=at.ends)
    ):
        return False
    if when.has_clock:
        if at.here is None:
            raise CannotTell("time_zone")
        if not _on_the_clock(when, at.here):
            return False
    if when.has_power:
        raise CannotTell("power")
    return True


def _within(
    amount: Fraction, least: Decimal | int | None, most: Decimal | int | None, *, ends: bool
) -> bool:
    """From the least on and below the most. Just before the end it is the other way round."""
    if ends:
        return (least is None or least < amount) and (most is None or amount <= most)
    return (least is None or least <= amount) and (most is None or amount < most)


def _on_the_clock(when: Restrictions, here: datetime) -> bool:
    if when.day_of_week and WEEKDAYS[here.weekday()] not in when.day_of_week:
        return False
    today, now = here.date(), here.time()
    if (when.start_date and today < when.start_date) or (when.end_date and today >= when.end_date):
        return False
    begins, ends = when.start_time or time(), when.end_time or time()
    if begins < ends:
        return begins <= now < ends
    # Over midnight, or until midnight. The same time twice is all day.
    return begins <= now or now < ends


def _round_up(found: _Found, periods: int) -> None:
    """To full steps: once for all of the energy, and once for the time of the last kind. What is
    missing is added to the last price."""
    timed = "PARKING_TIME" if "PARKING_TIME" in found.items else "TIME"
    for name in ("ENERGY", timed):
        items = found.items.get(name)
        if not items:
            continue
        last = items[-1]
        size = Fraction(last.component.step_size, STEPS[name])
        if size:
            whole = sum((item.volume for item in items), Fraction())
            # A full step can look like a little more, because each period was rounded.
            steps = ceil((whole - FINEST * periods) / size)
            last.volume += max(steps * size - whole, Fraction())


def _total(found: _Found, tariffs: Sequence[Tariff]) -> Reckoned:
    net = gross = Fraction()
    slack = CENT
    for items in found.items.values():
        for item in items:
            amount = item.volume * Fraction(item.component.price)
            net += amount
            gross += amount * (1 + Fraction(item.component.vat or 0) / 100)
            slack += CENT + item.volume * FINEST
    limits = [(tariff.min_price, tariff.max_price) for tariff in tariffs]
    if len(tariffs) > 1 and any(low or high for low, high in limits):
        raise CannotTell("limits")
    for low, high in limits:
        net, gross = _limited(net, gross, low, high)
    return Reckoned(net, gross, slack)


def _limited(
    net: Fraction, gross: Fraction, low: Price | None, high: Price | None
) -> tuple[Fraction, Fraction]:
    if low:
        net = max(net, Fraction(low.excl_vat))
        gross = max(gross, Fraction(low.incl_vat if low.incl_vat is not None else 0))
    if high:
        net = min(net, Fraction(high.excl_vat))
        gross = min(gross, Fraction(high.incl_vat)) if high.incl_vat is not None else gross
    return net, gross
