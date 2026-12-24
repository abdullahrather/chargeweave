"""What a session costs, worked out by hand and with random ones."""

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from chargeweave.pricing import Cost, Doing, Piece, Prices, Span, Times, cost

BERLIN = ZoneInfo("Europe/Berlin")
HOUR = timedelta(hours=1)
# A Friday, 18:00 in Germany.
EVENING = datetime(2027, 1, 8, 17, tzinfo=UTC)
NIGHT = Times(from_time=time(22), until_time=time(6))


def tariff(*parts: tuple[str, str, Times] | tuple[str, str], **more: Any) -> Prices:
    listed = [
        {"kind": kind, "price": price, "times": times[0] if times else Times()}
        for kind, price, *times in parts
    ]
    return Prices.model_validate({"currency": "EUR", "tax_percent": "19", "parts": listed, **more})


def amounts(found: Cost) -> list[tuple[str, float, int]]:
    return [(line.kind, float(line.quantity), line.amount) for line in found.lines]


def charged(begins: datetime, hours: float, kwh: float, doing: Doing = "charging") -> Piece:
    return Piece(begins, begins + hours * HOUR, Fraction(kwh), doing)


def test_a_usual_stop() -> None:
    prices = tariff(("start", "0.35"), ("energy", "0.49"), ("idle", "6"), idle_free_minutes=30)
    pieces = [charged(EVENING, 2, 40), charged(EVENING + 2 * HOUR, 1.5, 0, doing="idle")]
    found = cost(prices, EVENING, pieces, BERLIN)
    assert amounts(found) == [("start", 1, 35), ("energy", 40, 1960), ("idle", 1, 600)]
    # 25.95 with 19 % in it: 4.1433… of tax.
    assert (found.total, found.tax, found.net) == (2595, 414, 2181)


def test_a_price_for_the_night() -> None:
    prices = tariff(("energy", "0.29", NIGHT), ("energy", "0.49"), ("charging", "1.20"))
    # From 21:00 to 23:00, half of it at night.
    found = cost(prices, EVENING, [charged(EVENING + 3 * HOUR, 2, 22)], BERLIN)
    assert amounts(found) == [("energy", 11, 319), ("energy", 11, 539), ("charging", 2, 240)]


def test_the_first_price_that_counts_is_taken() -> None:
    summer = Times.model_validate(
        {"from_day": {"month": 4, "day": 1}, "until_day": {"month": 9, "day": 30}}
    )
    weekend = Times(weekdays=[5, 6])
    prices = tariff(("energy", "1", weekend), ("energy", "2", summer), ("energy", "3"))

    def price(at: datetime) -> Decimal:
        [line] = cost(prices, at, [Piece(at, at, Fraction(1))], BERLIN).lines
        return line.price

    assert price(EVENING) == 3
    assert price(EVENING + 24 * HOUR) == 1
    # The weekend begins at midnight in Germany, not in UTC.
    assert price(EVENING + 5.75 * HOUR) == 3
    assert price(EVENING + 6 * HOUR) == 1
    assert price(datetime(2027, 3, 31, 21, 59, tzinfo=UTC)) == 3
    assert price(datetime(2027, 3, 31, 22, tzinfo=UTC)) == 2
    assert price(datetime(2027, 9, 30, 21, 59, tzinfo=UTC)) == 2
    assert price(datetime(2027, 9, 30, 22, tzinfo=UTC)) == 3


def test_a_season_over_the_new_year() -> None:
    winter = Times.model_validate(
        {"from_day": {"month": 11, "day": 1}, "until_day": {"month": 2, "day": 29}}
    )
    days = [(10, 31), (11, 1), (12, 31), (1, 1), (2, 28), (3, 1)]
    found = [winter.include(datetime(2027, month, day, 12)) for month, day in days]
    assert found == [False, True, True, True, True, False]


@pytest.mark.parametrize(
    ("midnight", "hours"),
    [
        (datetime(2027, 3, 27, 23, tzinfo=UTC), 5),  # clocks go forward at 2:00
        (datetime(2027, 10, 30, 22, tzinfo=UTC), 7),  # and back at 3:00
        (datetime(2027, 5, 1, 22, tzinfo=UTC), 6),
    ],
)
def test_nights_are_as_long_as_they_are(midnight: datetime, hours: int) -> None:
    prices = tariff(("charging", "1", NIGHT))
    found = cost(prices, midnight, [charged(midnight, 12, 0)], BERLIN)
    assert amounts(found) == [("charging", hours, hours * 100)]


def test_free_minutes_are_given_once() -> None:
    prices = tariff(("idle", "6"), idle_free_minutes=30)
    pieces = [
        charged(EVENING, 0.25, 0, doing="idle"),
        charged(EVENING + 0.25 * HOUR, 1, 11),
        charged(EVENING + 1.25 * HOUR, 0.5, 0, doing="idle"),
    ]
    assert amounts(cost(prices, EVENING, pieces, BERLIN)) == [("idle", 0.25, 150)]


def test_half_a_cent_is_a_cent() -> None:
    piece = [Piece(EVENING, EVENING, Fraction("0.5"))]
    assert cost(tariff(("energy", "0.01")), EVENING, piece, BERLIN).total == 1
    assert cost(tariff(("energy", "0.0098")), EVENING, piece, BERLIN).total == 0


def test_without_prices_it_costs_nothing() -> None:
    found = cost(tariff(), EVENING, [charged(EVENING, 1, 11)], BERLIN)
    assert (found.lines, found.total, found.tax) == ([], 0, 0)


@pytest.mark.parametrize(
    "wrong",
    [
        {"from_time": "22:00"},
        {"from_time": "22:00", "until_time": "22:00"},
        {"from_time": "22:05", "until_time": "23:00"},
        {"from_time": "22:00Z", "until_time": "23:00"},
        {"weekdays": []},
        {"weekdays": [7]},
        {"from_day": {"month": 1, "day": 1}},
        {"from_day": {"month": 2, "day": 30}, "until_day": {"month": 3, "day": 1}},
    ],
)
def test_times_that_make_no_sense(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Times.model_validate(wrong)


prices_with_all = tariff(
    ("start", "1"),
    ("energy", "0.2913", NIGHT),
    ("energy", "0.49"),
    ("charging", "0.6", Times(weekdays=[4])),
    ("idle", "3.3333"),
    idle_free_minutes=20,
)


@given(
    start=st.datetimes(datetime(2027, 1, 1), datetime(2028, 1, 1), timezones=st.just(UTC)),
    lengths=st.lists(
        st.tuples(
            st.timedeltas(timedelta(seconds=1), timedelta(hours=20)),
            st.integers(0, 90_000),
            st.sampled_from(["charging", "idle", "waiting"]),
            st.integers(1, 99),
        ),
        min_size=1,
        max_size=5,
    ),
)
def test_it_doesnt_matter_into_how_many_pieces_a_session_is_cut(
    start: datetime, lengths: list[tuple[timedelta, int, Doing, int]]
) -> None:
    whole, cut, at = [], [], start
    for length, wh, doing, percent in lengths:
        kwh, ends = Fraction(wh, 1000), at + length
        whole.append(Piece(at, ends, kwh, doing))
        middle = at + length * percent // 100
        share = Fraction((middle - at) // timedelta.resolution, length // timedelta.resolution)
        cut.append(Piece(at, middle, kwh * share, doing))
        cut.append(Piece(middle, ends, kwh * (1 - share), doing))
        at = ends
    one, other = (cost(prices_with_all, start, pieces, BERLIN) for pieces in (whole, cut))
    assert one == other
    energy = sum(line.quantity for line in one.lines if line.kind == "energy")
    assert energy == sum(piece.kwh for piece in whole)
    assert all(line.amount >= 0 for line in one.lines)
    assert 0 <= one.tax <= one.total == one.net + one.tax
    # No line is more than half a cent off.
    for line in one.lines:
        assert abs(line.quantity * Fraction(line.price) * 100 - line.amount) <= Fraction(1, 2)


def test_each_line_says_when_it_came_together() -> None:
    prices = tariff(
        ("energy", "0.29", NIGHT), ("energy", "0.49"), ("idle", "6"), idle_free_minutes=30
    )
    # From 21:00 to 23:00, and then an hour of standing there.
    pieces = [charged(EVENING + 3 * HOUR, 2, 22), charged(EVENING + 5 * HOUR, 1, 0, doing="idle")]
    night, day, idle = cost(prices, EVENING, pieces, BERLIN).lines
    ten = EVENING + 4 * HOUR
    assert day.spans == [Span(ten - HOUR, ten, Fraction(11))]
    assert night.spans == [Span(ten, ten + HOUR, Fraction(11))]
    # The first half hour is free.
    assert idle.spans == [Span(ten + 1.5 * HOUR, ten + 2 * HOUR, Fraction(1, 2))]


def test_nobody_pays_for_the_time_without_power() -> None:
    prices = tariff(("charging", "1"), ("idle", "6"), ("energy", "0.5"))
    waiting = charged(EVENING, 3, 0, doing="waiting")
    assert cost(prices, EVENING, [waiting], BERLIN).lines == []
