"""What OCPI says about our prices means the same as they do."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from chargeweave.pricing import Day, Part, Prices, Times
from chargeweave.roaming.shown import DIMENSIONS, WEEKDAYS, evse, status, tariff

TODAY = date(2027, 6, 15)
clocks = st.integers(0, 95).map(lambda quarter: time(quarter // 4, quarter % 4 * 15))
days = st.dates(date(2028, 1, 1), date(2028, 12, 31)).map(
    lambda day: Day(month=day.month, day=day.day)
)


@st.composite
def times(draw: st.DrawFn) -> Times:
    clock = draw(st.none() | st.lists(clocks, min_size=2, max_size=2, unique=True))
    season = draw(st.none() | st.tuples(days, days))
    weekdays = draw(st.none() | st.lists(st.integers(0, 6), min_size=1, unique=True))
    return Times(
        from_time=clock[0] if clock else None,
        until_time=clock[1] if clock else None,
        from_day=season[0] if season else None,
        until_day=season[1] if season else None,
        weekdays=weekdays,
    )


def applies(when: dict[str, Any], at: datetime) -> bool:
    """As a partner reads the restrictions."""
    now, today = f"{at:%H:%M}", at.date().isoformat()
    if "start_time" in when:
        begins, ends = when["start_time"], when["end_time"]
        inside = begins <= now < ends if begins < ends else now >= begins or now < ends
        if not inside:
            return False
    if "start_date" in when and not when["start_date"] <= today < when["end_date"]:
        return False
    return "day_of_week" not in when or WEEKDAYS[at.weekday()] in when["day_of_week"]


@given(
    st.lists(st.tuples(st.sampled_from(["energy", "idle"]), times()), max_size=4),
    st.integers(0, 500 * 96),
)
def test_the_same_price_at_every_moment(some: list[tuple[Any, Times]], quarters: int) -> None:
    at = datetime(2027, 6, 15) + quarters * timedelta(minutes=15)  # local
    parts = [
        Part(kind=kind, price=Decimal(number + 1), times=when)
        for number, (kind, when) in enumerate(some)
    ]
    prices = Prices(currency="EUR", tax_percent=Decimal(0), parts=parts)
    elements = tariff(prices, datetime(2027, 1, 1, tzinfo=UTC), None, TODAY)["elements"]
    for kind in ("energy", "idle"):
        ours = next((float(p.price) for p in parts if p.kind == kind and p.times.include(at)), None)
        theirs = next(
            (
                component["price"]
                for element in elements
                for component in element["price_components"]
                if component["type"] == DIMENSIONS[kind]
                and applies(element.get("restrictions", {}), at)
            ),
            None,
        )
        assert ours == theirs


def test_prices_are_without_the_tax() -> None:
    prices = Prices(
        currency="EUR",
        tax_percent=Decimal(19),
        parts=[Part(kind="energy", price=Decimal("0.49")), Part(kind="idle", price=Decimal(6))],
        idle_free_minutes=30,
    )
    begins, ends = datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 8, 1, tzinfo=UTC)
    shown = tariff(prices, begins, ends, TODAY)
    assert [one["price_components"] for one in shown["elements"]] == [
        [{"type": "ENERGY", "price": 0.4118, "vat": 19.0, "step_size": 1}],
        [{"type": "PARKING_TIME", "price": 5.042, "vat": 19.0, "step_size": 1}],
    ]
    assert shown["start_date_time"] == "2027-01-01T00:00:00.000Z"
    assert shown["end_date_time"] == "2027-08-01T00:00:00.000Z"
    assert "30 minutes" in shown["tariff_alt_text"][0]["text"]


def test_free_charging_says_so() -> None:
    prices = Prices(currency="EUR", tax_percent=Decimal(19), parts=[])
    [element] = tariff(prices, datetime(2027, 1, 1, tzinfo=UTC), None, TODAY)["elements"]
    assert [(one["type"], one["price"]) for one in element["price_components"]] == [("FLAT", 0.0)]


@pytest.mark.parametrize(
    ("connectors", "said"),
    [
        ({"available"}, "AVAILABLE"),
        ({"available", "faulted"}, "AVAILABLE"),
        ({"available", "charging"}, "CHARGING"),
        ({"finishing"}, "CHARGING"),
        ({"occupied"}, "CHARGING"),
        ({"reserved"}, "RESERVED"),
        ({"faulted"}, "OUTOFORDER"),
        ({"unavailable"}, "INOPERATIVE"),
        ({"faulted", "unavailable"}, "INOPERATIVE"),
    ],
)
def test_the_state_of_a_charging_point(connectors: set[str], said: str) -> None:
    assert status(online=True, reserved=False, connectors=connectors) == said
    assert status(online=False, reserved=False, connectors=connectors) == "UNKNOWN"


def test_a_reservation_that_only_we_know_of() -> None:
    assert status(online=True, reserved=True, connectors={"available"}) == "RESERVED"
    assert status(online=True, reserved=True, connectors={"charging"}) == "CHARGING"


@pytest.mark.parametrize(
    ("plug", "kilowatts", "kind", "amps", "cable"),
    [
        ("type_2", "3.7", "AC_1_PHASE", 16, "SOCKET"),
        ("type_2", "11", "AC_3_PHASE", 16, "SOCKET"),
        ("type_2", "22", "AC_3_PHASE", 32, "SOCKET"),
        ("type_2", "43", "AC_3_PHASE", 62, "CABLE"),
        ("ccs", "150", "DC", 500, "CABLE"),
        ("ccs", "1000", "DC", 1000, "CABLE"),
        ("chademo", "50", "DC", 125, "CABLE"),
    ],
)
def test_what_there_is_for_the_car(
    plug: str, kilowatts: str, kind: str, amps: int, cable: str
) -> None:
    described = evse(
        evse_id="DE*ONE*E1",
        name="A name that is too long",
        status="AVAILABLE",
        connectors=[1],
        plug=plug,
        kilowatts=Decimal(kilowatts),
        tariffs=[],
    )
    assert "physical_reference" not in described
    [one] = described["connectors"]
    assert (one["power_type"], one["max_amperage"], one["format"]) == (kind, amps, cable)
    assert one["max_electric_power"] == float(kilowatts) * 1000
