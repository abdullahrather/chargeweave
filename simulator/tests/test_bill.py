"""The simulator's own bill, worked out by hand."""

from datetime import UTC, datetime, timedelta
from typing import Any

from chargeweave_simulator.bill import bill, compare_cost

# A Friday, 21:00 in Germany.
NINE = datetime(2027, 1, 8, 20, tzinfo=UTC)
PRICES: dict[str, Any] = {
    "currency": "EUR",
    "tax_percent": "19",
    "idle_free_minutes": 10,
    "parts": [
        {"kind": "energy", "price": "0.29", "times": {"from_time": "22:00", "until_time": "06:00"}},
        {"kind": "energy", "price": "0.49", "times": {}},
        {"kind": "idle", "price": "6", "times": {}},
        {"kind": "start", "price": "0.35", "times": {}},
    ],
}


def read(*readings: tuple[float, int]) -> list[tuple[datetime, int]]:
    return [(NINE + timedelta(minutes=minute), wh) for minute, wh in readings]


def test_a_stop_over_a_change_of_prices() -> None:
    # 11 kWh in each hour, and then half an hour of standing there.
    assert bill(read((0, 500), (120, 22_500), (150, 22_500)), PRICES) == {
        0: 319,
        1: 539,
        2: 200,
        3: 35,
    }


def test_a_short_pause_is_no_standing() -> None:
    readings = read((0, 0), (4, 0), (10, 1000), (14, 1000), (30, 3000), (60, 3000))
    # Of the last half hour, ten minutes are free.
    assert bill(readings, PRICES)[2] == 200


def costs(total: int, *lines: tuple[int, str, int]) -> dict[str, Any]:
    listed = [{"part": part, "kind": kind, "amount": amount} for part, kind, amount in lines]
    return {"results": [{"currency": "EUR", "total": total, "lines": listed, "prices": PRICES}]}


def test_it_finds_what_the_server_got_wrong() -> None:
    readings = read((0, 0), (60, 11_000), (90, 11_000))
    right = costs(774, (1, "energy", 539), (2, "idle", 200), (3, "start", 35))
    totals = [("session", 700), ("session", -700), ("session", 774), ("payment", -774)]
    booked = [{"kind": kind, "total": total} for kind, total in totals]
    found = compare_cost(readings, right, booked, was_held=False)
    assert (found.differences, found.mine) == ([], 774)

    wrong = costs(773, (1, "energy", 539), (2, "idle", 199), (3, "start", 35))
    found = compare_cost(readings, wrong, booked, was_held=False)
    assert found.differences == [
        "price 3 comes to 200 cents, but the server says 199",
        "it costs 773 cents, but 774 are booked",
    ]
    # Only the server knows how long the car had to wait.
    found = compare_cost(readings, wrong, [{"kind": "session", "total": 773}], was_held=True)
    assert (found.differences, found.mine) == ([], 574)
