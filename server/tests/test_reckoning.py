"""What a partner's bill has to come to."""

from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from chargeweave.prices import MARKET
from chargeweave.pricing import HOUR, Part, PartKind, Piece, Prices, Times, cost, ratio
from chargeweave.roaming import shown
from chargeweave.roaming.reckoning import CannotTell, reckon
from chargeweave.roaming.theirs import Bill

from .test_recorder import at
from .test_roaming_shown import times

KINDS: list[PartKind] = ["start", "energy", "charging", "idle"]
STATION = UUID("019b0000-0000-7000-8000-000000000002")
PLACE = {
    "location": {
        "id": "019b0000-0000-7000-8000-000000000001",
        "name": "Harbour",
        "address": "Quay 1",
        "postal_code": "24103",
        "city": "Kiel",
        "country": "DEU",
        "coordinates": {"latitude": "54.0", "longitude": "10.0"},
    },
    "number": "DE*ONE*E1",
    "plug": "ccs",
    "kilowatts": "150",
}
DRIVER = {
    "cdr_token": {
        "country_code": "DE",
        "party_id": "TWO",
        "uid": "CAFE",
        "type": "RFID",
        "contract_id": "DE-TWO-1",
    },
    "auth_method": "WHITELIST",
}
OURS = {"country_code": "DE", "party_id": "ONE", "id": "x", "last_updated": "2027-01-01T00:00:00Z"}


def price(kind: str, amount: float, step: int = 1, **when: Any) -> dict[str, Any]:
    component = {"type": kind, "price": amount, "vat": 20.0, "step_size": step}
    return {"price_components": [component], **({"restrictions": when} if when else {})}


def bill(elements: list[Any], *parts: tuple[int, dict[str, float]], **more: Any) -> Bill:
    """Of a session that begins on a Monday in Berlin. Each part begins so many minutes later."""
    begins = datetime(2027, 6, 14, 16, 55, tzinfo=MARKET)
    *periods, (length, _) = parts
    tariff = {**OURS, "id": "T", "currency": "EUR", "elements": elements, **more}
    return Bill.model_validate(
        {
            **OURS,
            **DRIVER,
            "start_date_time": begins,
            "end_date_time": begins + timedelta(minutes=length),
            "cdr_location": {
                **PLACE["location"],  # type: ignore[dict-item]
                "evse_uid": "1",
                "evse_id": "1",
                "connector_id": "1",
                "connector_standard": "CHADEMO",
                "connector_format": "CABLE",
                "connector_power_type": "DC",
            },
            "currency": "EUR",
            "tariffs": [tariff],
            "charging_periods": [
                {
                    "start_date_time": begins + timedelta(minutes=minutes),
                    "dimensions": [{"type": k, "volume": v} for k, v in volumes.items()],
                }
                for minutes, volumes in periods
            ],
            "total_cost": {"excl_vat": 1.0},
            "total_energy": 0,
            "total_time": 0,
        }
    )


@given(
    st.lists(st.tuples(st.sampled_from(KINDS), st.integers(0, 90), times()), max_size=5),
    st.lists(
        st.tuples(
            st.integers(0, 200),
            st.integers(0, 40),
            st.sampled_from(["charging", "idle", "waiting"]),
        ),
        min_size=1,
        max_size=5,
    ),
    st.integers(0, 60),
    st.integers(0, 200 * 24 * 60),
)
def test_our_own_bills_are_right(
    some: list[tuple[PartKind, int, Times]],
    parts: list[tuple[int, int, Any]],
    free: int,
    minute: int,
) -> None:
    """As a partner of our own kind looks at them."""
    prices = Prices(
        currency="EUR",
        tax_percent=Decimal(19),
        parts=[
            Part(kind=kind, price=Decimal(price) / 100, times=when) for kind, price, when in some
        ],
        idle_free_minutes=free,
    )
    now = begins = at(minute)
    pieces = []
    for minutes, kwh, doing in parts:
        pieces.append(Piece(now, now + timedelta(minutes=minutes), Fraction(kwh), doing))
        now = pieces[-1].ends
    ours = cost(prices, begins, pieces, MARKET)
    amount = {"excl_vat": ours.net / 100, "incl_vat": ours.total / 100}
    session = shown.session(
        PLACE,
        DRIVER,
        (STATION, 1),
        1,
        begins,
        now,
        Decimal(sum(kwh for _, kwh, _ in parts)),
        {"currency": "EUR", "total_cost": amount},
    )
    day = begins.astimezone(MARKET).date()
    tariff = {**OURS, "id": "T", **shown.tariff(prices, begins, None, day)}
    body = shown.bill(
        session, STATION, PLACE, 1, ratio(now - begins, HOUR), prices, tariff, {}, pieces, MARKET
    )
    found = reckon(Bill.model_validate({**OURS, **body}), MARKET)
    assert abs(found.net * 100 - ours.net) <= found.slack * 100
    assert abs(found.gross * 100 - ours.total) <= found.slack * 100


STEPS = [
    price("TIME", 1.2, 1800, end_time="17:00"),
    price("TIME", 2.4, 900, start_time="17:00"),
    price("PARKING_TIME", 1.0, 900, end_time="20:00"),
]


@pytest.mark.parametrize(
    ("elements", "parts", "net"),
    [
        # Standing for 2 minutes counts as 15. The time of charging isn't rounded then.
        (STEPS, [(0, {"TIME": 5 / 60}), (5, {"TIME": 5 / 60}), (10, {"PARKING_TIME": 2 / 60}),
                 (12, {})], 0.55),
        # 35 minutes of charging count as 45, and the rest of them has the last price.
        (STEPS, [(0, {"TIME": 5 / 60}), (5, {"TIME": 30 / 60}), (35, {})], 0.1 + 40 / 60 * 2.4),
        # 101 Wh count as 125, and exactly 100 as 100.
        ([price("ENERGY", 0.25, 25)], [(0, {"ENERGY": 0.101}), (9, {})], 0.03125),
        ([price("ENERGY", 0.25, 25)], [(0, {"ENERGY": 0.1}), (9, {})], 0.025),
        # A third of an hour isn't a little more than 20 minutes.
        ([price("TIME", 3, 600)], [(0, {"TIME": 0.3333}), (20, {})], 1),
        ([price("TIME", 3, 600)], [(0, {"TIME": 0.3334}), (20, {})], 1),
        # Free for half an hour, and dearer after an hour.
        (
            [
                price("ENERGY", 0, max_duration=1800),
                price("ENERGY", 0.25, max_duration=3600),
                price("ENERGY", 0.4),
            ],
            [(0, {"ENERGY": 5}), (30, {"ENERGY": 1.2}), (40, {})],
            0.3,
        ),
        (
            [price("ENERGY", 1, max_kwh=5), price("ENERGY", 2, min_kwh=5)],
            [(0, {"ENERGY": 5}), (30, {"ENERGY": 1}), (40, {})],
            7,
        ),
        # The start costs once, by the price at that moment. What has no price is free.
        (
            [price("FLAT", 2, day_of_week=["MONDAY"]), price("FLAT", 5)],
            [(0, {"ENERGY": 5}), (30, {"ENERGY": 1}), (40, {})],
            2,
        ),
        # The price of a reservation isn't one of charging.
        (
            [price("TIME", 9, reservation="RESERVATION"), price("TIME", 1)],
            [(0, {"TIME": 1}), (60, {})],
            1,
        ),
    ],
)  # fmt: skip
def test_what_it_comes_to(elements: Any, parts: Any, net: float) -> None:
    found = reckon(bill(elements, *parts), MARKET)
    assert float(found.net) == pytest.approx(net, abs=0.0004)
    assert float(found.gross) == pytest.approx(net * 1.2, abs=0.0005)


def test_the_least_and_the_most() -> None:
    parts: list[Any] = [(0, {"ENERGY": 10.0}), (30, {})]
    low = bill([price("ENERGY", 0.1)], *parts, min_price={"excl_vat": 3, "incl_vat": 3.6})
    found = reckon(low, None)
    assert (float(found.net), float(found.gross)) == (3, 3.6)
    high = bill([price("ENERGY", 1)], *parts, max_price={"excl_vat": 5})
    found = reckon(high, None)
    assert (float(found.net), float(found.gross)) == (5, 12)


@pytest.mark.parametrize(
    ("elements", "parts", "why"),
    [
        ([price("ENERGY", 1, max_power=16)], [(0, {"ENERGY": 1}), (9, {})], "power"),
        # The partner should have begun a new period at five.
        ([price("ENERGY", 1, end_time="17:00")], [(0, {"ENERGY": 1}), (9, {})], "period"),
        ([price("ENERGY", 1)], [(0, {"RESERVATION_TIME": 1}), (60, {})], "reservation"),
    ],
)
def test_what_cannot_be_known(elements: Any, parts: Any, why: str) -> None:
    with pytest.raises(CannotTell) as told:
        reckon(bill(elements, *parts), MARKET)
    assert told.value.why == why


def test_what_is_missing() -> None:
    one = bill([price("ENERGY", 1, end_time="17:00")], (0, {"ENERGY": 1}), (5, {}))
    assert reckon(one, MARKET).net == 1
    dollars = one.tariffs[0].model_copy(update={"currency": "USD"})
    other = one.tariffs[0].model_copy(update={"id": "U"})
    for changed, zone, why in (
        (one, None, "time_zone"),
        (one.model_copy(update={"tariffs": []}), MARKET, "no_prices"),
        (one.model_copy(update={"tariffs": [dollars]}), MARKET, "currency"),
        (one.model_copy(update={"tariffs": [*one.tariffs, other]}), MARKET, "which_prices"),
    ):
        with pytest.raises(CannotTell) as told:
            reckon(changed, zone)
        assert told.value.why == why
