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
# `waiting`: load management let the car have nothing. No driver pays for that time.
type Doing = Literal["charging", "idle", "waiting"]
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

    def which(self, kind: PartKind, here: datetime) -> int | None:
        """The part of this kind that counts then, by the clock at the site."""
        for number, part in enumerate(self.parts):
            if part.kind == kind and part.times.include(here):
                return number
        return None


@dataclass(frozen=True)
class Piece:
    """A part of a session in which nothing changes."""

    begins: datetime
    ends: datetime
    kwh: Fraction = Fraction()
    doing: Doing = "charging"


@dataclass(frozen=True)
class Span:
    """When a part of a quantity came together. It has no length if it was all at one moment."""

    begins: datetime
    ends: datetime
    quantity: Fraction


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
    spans: list[Span]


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
    spans: dict[int, list[Span]] = {}

    def count(kind: PartKind, begins: datetime, ends: datetime, quantity: Fraction) -> None:
        number = prices.which(kind, begins.astimezone(zone)) if quantity else None
        if number is not None:
            _add(spans.setdefault(number, []), Span(begins, ends, quantity))

    count("start", started_at, started_at, Fraction(1))
    free = timedelta(minutes=prices.idle_free_minutes)
    for piece in pieces:
        whole = piece.ends - piece.begins
        if not whole:
            # All of it at one moment.
            count("energy", piece.begins, piece.begins, piece.kwh)
        for begins, ends in quarters(piece.begins, piece.ends):
            length = ends - begins
            count("energy", begins, ends, piece.kwh * ratio(length, whole))
            if piece.doing == "charging":
                count("charging", begins, ends, ratio(length, HOUR))
            elif piece.doing == "idle":
                unpaid = min(free, length)
                free -= unpaid
                count("idle", begins + unpaid, ends, ratio(length - unpaid, HOUR))
    lines = [
        _line(number, part, spans[number])
        for number, part in enumerate(prices.parts)
        if number in spans
    ]
    total = sum(line.amount for line in lines)
    return Cost(prices.currency, lines, tax_in(total, Fraction(prices.tax_percent)))


def tax_in(total: int, percent: Fraction) -> int:
    """What of an amount in hundredths is tax."""
    return round_half_up(total * percent / (100 + percent))


def _add(spans: list[Span], new: Span) -> None:
    """One that goes on where the last one ended makes that one longer."""
    if spans and spans[-1].begins < spans[-1].ends == new.begins:
        last = spans.pop()
        new = Span(last.begins, new.ends, last.quantity + new.quantity)
    spans.append(new)


def _line(number: int, part: Part, spans: list[Span]) -> Line:
    quantity = sum((span.quantity for span in spans), Fraction())
    amount = round_half_up(quantity * Fraction(part.price) * 100)
    return Line(number, part.kind, part.price, quantity, amount, spans)


HOUR = timedelta(hours=1)
_TICK = timedelta(microseconds=1)


def ratio(one: timedelta, other: timedelta) -> Fraction:
    """Exact, which dividing them isn't."""
    return Fraction(one // _TICK, other // _TICK)


def quarters(begins: datetime, ends: datetime) -> Iterator[tuple[datetime, datetime]]:
    """Cut at each full quarter of an hour."""
    begins, ends = begins.astimezone(UTC), ends.astimezone(UTC)
    while begins < ends:
        full = begins.replace(minute=begins.minute // 15 * 15, second=0, microsecond=0) + QUARTER
        yield begins, min(full, ends)
        begins = full


def round_half_up(hundredths: Fraction) -> int:
    """Half up, as on every bill."""
    whole, rest = divmod(hundredths.numerator, hundredths.denominator)
    return whole + (2 * rest >= hundredths.denominator)
