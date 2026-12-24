"""What a charging session costs, line by line.

Plain functions without a database, like in sharing.py. All prices contain the tax, as drivers see
them. Quantities are exact until the end: each line is rounded once, and the total is the sum of
the lines.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, Field, model_validator

# Prices change only at these, so that it doesn't matter when clocks do: that is always at a full
# quarter, too.
QUARTER = timedelta(minutes=15)

type PartKind = Literal["start", "energy", "charging", "idle"]
# Those with a hundredth as their smallest unit.
type Currency = Literal["EUR", "CHF", "CZK", "DKK", "GBP", "NOK", "PLN", "SEK", "USD"]


def _quarter(at: time) -> time:
    if at.tzinfo:
        raise ValueError("the clock at the site counts")
    if at.minute % 15 or at.second or at.microsecond:
        raise ValueError("not a full quarter of an hour")
    return at


type Clock = Annotated[time, AfterValidator(_quarter)]


class Day(BaseModel, frozen=True):
    """A day of any year."""

    month: Annotated[int, Field(ge=1, le=12)]
    day: Annotated[int, Field(ge=1, le=31)]

    @model_validator(mode="after")
    def _there(self) -> Self:
        date(2028, self.month, self.day)  # a leap year
        return self


class Times(BaseModel, frozen=True):
    """When a price counts. What isn't given doesn't matter."""

    from_time: Clock | None = None
    until_time: Clock | None = Field(
        default=None, description="Not included. Earlier than `from_time`: on the next day."
    )
    weekdays: Annotated[list[Annotated[int, Field(ge=0, le=6)]], Field(min_length=1)] | None = (
        Field(default=None, description="0 is Monday. After midnight it is the next day.")
    )
    from_day: Day | None = None
    until_day: Day | None = Field(
        default=None, description="Included. Earlier than `from_day`: in the next year."
    )

    @model_validator(mode="after")
    def _from_and_until(self) -> Self:
        if (self.from_time is None) != (self.until_time is None):
            raise ValueError("either both times or none")
        if self.from_time is not None and self.from_time == self.until_time:
            raise ValueError("the times are the same")
        if (self.from_day is None) != (self.until_day is None):
            raise ValueError("either both days or none")
        return self

    def include(self, at: datetime) -> bool:
        """At is by the clock at the site."""
        if self.weekdays is not None and at.weekday() not in self.weekdays:
            return False
        if self.from_time is not None and self.until_time is not None:
            now = at.time()
            if not _between(self.from_time <= now, now < self.until_time, self.wraps_midnight):
                return False
        if self.from_day is not None and self.until_day is not None:
            first, today, last = (
                (one.month, one.day) for one in (self.from_day, at, self.until_day)
            )
            return _between(first <= today, today <= last, last < first)
        return True

    @property
    def wraps_midnight(self) -> bool:
        assert self.from_time is not None  # noqa: S101  # only asked with both times
        assert self.until_time is not None  # noqa: S101
        return self.until_time < self.from_time


def _between(after_first: bool, before_last: bool, wraps: bool) -> bool:
    return (after_first or before_last) if wraps else (after_first and before_last)


class Part(BaseModel, frozen=True):
    """One price. Of several of a kind, the first that counts at a moment is taken."""

    kind: PartKind = Field(
        description="`start`: once. `energy`: for a kWh. `charging`: for an hour in which the car "
        "charges. `idle`: for an hour in which it only stands there."
    )
    price: Annotated[Decimal, Field(ge=0, le=10_000, decimal_places=4)]
    times: Times = Times()


class Prices(BaseModel, frozen=True):
    currency: Currency
    tax_percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)] = Field(
        description="The prices contain it."
    )
    parts: Annotated[list[Part], Field(max_length=50)] = Field(
        description="Nothing is charged for what has no price."
    )
    idle_free_minutes: Annotated[int, Field(ge=0, le=1440)] = Field(
        default=0, description="So long a car may stand there after or between charging."
    )


@dataclass(frozen=True)
class Piece:
    """A part of a session in which nothing changes."""

    begins: datetime
    ends: datetime
    kwh: Fraction = Fraction()
    charging: bool = True


@dataclass(frozen=True)
class Line:
    # Which of the parts.
    part: int
    kind: PartKind
    price: Decimal
    # Kilowatt-hours, hours, or 1 for the start.
    quantity: Fraction
    # In hundredths, with the tax.
    amount: int


@dataclass(frozen=True)
class Cost:
    currency: Currency
    lines: list[Line]
    tax: int

    @property
    def total(self) -> int:
        return sum(line.amount for line in self.lines)

    @property
    def net(self) -> int:
        return self.total - self.tax


def cost(prices: Prices, started_at: datetime, pieces: Sequence[Piece], zone: ZoneInfo) -> Cost:
    """The pieces are in order and don't overlap. Between two of them nothing is charged."""
    quantities: dict[int, Fraction] = {}

    def count(kind: PartKind, at: datetime, quantity: Fraction) -> None:
        here = at.astimezone(zone)
        for number, part in enumerate(prices.parts):
            if part.kind == kind and part.times.include(here):
                quantities[number] = quantities.get(number, Fraction()) + quantity
                return

    count("start", started_at, Fraction(1))
    free = timedelta(minutes=prices.idle_free_minutes)
    for piece in pieces:
        whole = piece.ends - piece.begins
        if not whole:
            # All of it at one moment.
            count("energy", piece.begins, piece.kwh)
        for begins, ends in _quarters(piece.begins, piece.ends):
            length = ends - begins
            count("energy", begins, piece.kwh * _ratio(length, whole))
            if piece.charging:
                count("charging", begins, _ratio(length, _HOUR))
                continue
            unpaid = min(free, length)
            free -= unpaid
            count("idle", begins, _ratio(length - unpaid, _HOUR))
    lines = [
        Line(number, part.kind, part.price, quantity, _round(quantity * Fraction(part.price) * 100))
        for number, part in enumerate(prices.parts)
        if (quantity := quantities.get(number))
    ]
    total = sum(line.amount for line in lines)
    percent = Fraction(prices.tax_percent)
    return Cost(prices.currency, lines, _round(total * percent / (100 + percent)))


_HOUR = timedelta(hours=1)
_TICK = timedelta(microseconds=1)


def _ratio(one: timedelta, other: timedelta) -> Fraction:
    """Exact, which dividing them isn't."""
    return Fraction(one // _TICK, other // _TICK)


def _quarters(begins: datetime, ends: datetime) -> Iterator[tuple[datetime, datetime]]:
    """Cut at each full quarter of an hour."""
    begins, ends = begins.astimezone(UTC), ends.astimezone(UTC)
    while begins < ends:
        full = begins.replace(minute=begins.minute // 15 * 15, second=0, microsecond=0) + QUARTER
        yield begins, min(full, ends)
        begins = full


def _round(hundredths: Fraction) -> int:
    """Half up, as on every bill."""
    whole, rest = divmod(hundredths.numerator, hundredths.denominator)
    return whole + (2 * rest >= hundredths.denominator)
