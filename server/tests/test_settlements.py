"""Owners of sites get what was agreed, once for each month, whatever is reported late."""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from sqlalchemy import text

from chargeweave import settlements
from chargeweave.database import Sessions
from chargeweave.ledger import after
from chargeweave.prices import MARKET
from chargeweave.settlements import Settler, shares

from .test_costs import EUR, PRICES, add_prices, bill, end, start
from .test_ledger import get
from .test_payments import HALF_AN_HOUR_IDLE, LATE
from .test_recorder import Bench, at, bench

__all__ = ["bench"]

HOTEL = {"name": "Hotel Seeblick", "address": "Strandweg 1\n24103 Kiel"}
NOW = f"{datetime.now(UTC).astimezone(MARKET):%Y-%m}"


def before(month: str, months: int = 1) -> str:
    year, left = divmod(int(month[:4]) * 12 + int(month[5:]) - 1 - months, 12)
    return f"{year}-{left + 1:02}"


LAST = before(NOW)


def path(bench: Bench) -> str:
    [site] = get(bench, "/sites")
    return f"/organisations/{bench.organisation}/sites/{site['id']}/agreement"


def agree(bench: Bench, percent: float = 0, per_kwh: float = 0) -> Any:
    body = HOTEL | {"percent": percent, "per_kwh": per_kwh}
    status, found = bench.api.call("PUT", path(bench), body, bench.token)
    assert status == 200, found
    return found


def change(bench: Bench, *statements: str) -> None:
    """Past what the database refuses otherwise."""
    with bench.owner.begin() as db:
        db.execute(text("SET LOCAL session_replication_role = replica"))
        for statement in statements:
            db.execute(text(statement))


def a_month_passes(bench: Bench) -> None:
    """Everything so far happened a month earlier."""
    change(
        bench,
        f"UPDATE ledger_transactions SET booked_at = '{LAST}-15 12:00Z'"
        f" WHERE booked_at >= '{NOW}-01'",
        f"UPDATE agreements SET next_month = '{LAST}'",
    )


def settle(bench: Bench, servers: int = 1) -> None:
    async def look(sessions: Sessions) -> None:
        await asyncio.gather(*(Settler(sessions).look() for _ in range(servers)))

    bench.api.in_server(look)


def charge(bench: Bench, name: str = "a") -> None:
    bench.report(start(name), end(30, 11_000, 2, name))
    bill(bench)


def test_a_month_is_settled_once(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    assert get(bench, path(bench).removeprefix(f"/organisations/{bench.organisation}")) is None
    assert agree(bench, 40, 0.02)["so_far"] == []
    charge(bench)
    # 5.35 with 0.85 tax, and 10 kWh.
    [so_far] = agree(bench, 40, 0.02)["so_far"]
    assert so_far == {
        "month": NOW,
        "currency": "EUR",
        "sessions": 1,
        "kwh": 10,
        "revenue": 450,
        "amount": 180 + 20,
    }
    settle(bench)
    assert get(bench, "/statements") == []

    a_month_passes(bench)
    settle(bench, servers=4)
    settle(bench)
    [statement] = get(bench, "/statements")
    assert {key: statement[key] for key in so_far} == so_far | {"month": LAST}
    assert (statement["site"], statement["owner"]) == ("Harbour", "Hotel Seeblick")
    balances = {one["account"]: one["amount"] for one in get(bench, "/ledger/balances")}
    assert (balances["shares"], balances["owners"]) == (200, -200)
    assert sum(balances.values()) == 0
    booking = get(bench, "/ledger")[0]
    assert (booking["kind"], booking["share"], booking["total"]) == ("settlement", 200, 0)
    assert (booking["session_id"], booking["station"]) == (None, None)
    assert agree(bench, 40, 0.02)["so_far"] == []


def test_what_is_reported_late_is_in_the_next_statement(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    agree(bench, 50)
    bench.report(start(), *HALF_AN_HOUR_IDLE)
    bill(bench)
    a_month_passes(bench)
    settle(bench)
    [settled] = get(bench, "/statements")
    bench.report(LATE)
    bill(bench)
    # It costs less than what was settled.
    cost = bench.sessions()[0]["cost"]["amount"]
    revenue = cost - round(cost * 19 / 119)
    assert revenue < settled["revenue"]
    [so_far] = agree(bench, 50)["so_far"]
    assert (so_far["sessions"], so_far["kwh"], so_far["revenue"]) == (
        0,
        0,
        revenue - settled["revenue"],
    )
    assert so_far["amount"] < 0
    assert get(bench, "/statements") == [settled]


def test_more_energy_for_the_same_price_counts_too(bench: Bench) -> None:
    """Here drivers pay for the start only, and the owner of the site for the electricity."""
    prices = {**EUR, "parts": [{"kind": "start", "price": 5}]}
    add_prices(bench, prices, at(-60))
    agree(bench, per_kwh=0.3)
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    bench.report(end(31, 16_000, 2))
    bill(bench)
    [so_far] = agree(bench, per_kwh=0.3)["so_far"]
    session = bench.sessions()[0]
    assert so_far["sessions"] == 1
    assert so_far["kwh"] == session["energy_wh"] / 1000
    assert so_far["amount"] == round(so_far["kwh"] * 30)


def test_months_without_a_server_are_settled_afterwards(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    agree(bench, 100)
    charge(bench)
    charge(bench, "b")
    first = before(NOW, 3)
    change(
        bench,
        f"UPDATE ledger_transactions SET booked_at = CASE WHEN id = (SELECT id FROM"
        f" ledger_transactions ORDER BY id LIMIT 1) THEN '{first}-10'::timestamptz"
        f" ELSE '{LAST}-10' END",
        f"UPDATE agreements SET next_month = '{first}'",
    )
    settle(bench)
    found = [(one["month"], one["amount"]) for one in get(bench, "/statements")]
    assert found == [(LAST, 450), (first, 450)]


def test_the_last_month_of_a_site_that_is_gone(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    agree(bench, 10)
    charge(bench)
    a_month_passes(bench)
    with bench.owner.begin() as db:
        db.execute(text("DELETE FROM stations"))
        db.execute(text("DELETE FROM sites"))
    settle(bench)
    [statement] = get(bench, "/statements")
    assert (statement["site"], statement["kwh"], statement["amount"]) == ("Harbour", 10, 45)


def test_nobody_gets_anything_any_more(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    agree(bench, 10)
    charge(bench)
    a_month_passes(bench)
    assert bench.api.call("DELETE", path(bench), token=bench.token)[0] == 204
    settle(bench)
    assert get(bench, "/statements") == []


def test_one_that_can_not_be_settled_does_not_stop_the_others(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_prices(bench, PRICES, at(-60))
    agree(bench, 10)
    charge(bench)
    a_month_passes(bench)

    async def fail(*_: Any) -> None:
        raise RuntimeError("the power is gone")

    with monkeypatch.context() as broken:
        broken.setattr(settlements, "book_settlement", fail)
        settle(bench)
    # No statement without its booking.
    assert get(bench, "/statements") == []
    settle(bench)
    assert len(get(bench, "/statements")) == 1


@pytest.mark.parametrize("language", ["en", "de"])
def test_the_file(bench: Bench, language: str) -> None:
    add_prices(bench, PRICES, at(-60))
    agree(bench, 40, 0.0225)
    charge(bench)
    a_month_passes(bench)
    settle(bench)
    [statement] = get(bench, "/statements")
    url = f"/organisations/{bench.organisation}/statements/{statement['id']}?language={language}"
    headers = {"Authorization": f"Bearer {bench.token}"}
    answer = bench.api._client.get(url, headers=headers)
    assert answer.content.startswith(b"%PDF")
    assert LAST in answer.headers["content-disposition"]


@pytest.mark.parametrize(
    "wrong",
    [
        {"percent": 0, "per_kwh": 0},
        {"percent": 101},
        {"percent": -1},
        {"per_kwh": -0.01},
        {"per_kwh": 0.00001},
        {"name": ""},
        {"address": ""},
    ],
)
def test_what_can_not_be_agreed(bench: Bench, wrong: dict[str, Any]) -> None:
    body = HOTEL | {"percent": 10, "per_kwh": 0} | wrong
    assert bench.api.call("PUT", path(bench), body, bench.token)[0] == 422


def test_the_month_after() -> None:
    assert [after(month) for month in ("2027-01", "2027-11", "2027-12")] == [
        "2027-02",
        "2027-12",
        "2028-01",
    ]


@given(st.integers(0, 10**9), st.decimals(0, 10**6, places=3), st.decimals(0, 100, places=2))
def test_nobody_gets_more_than_there_is(revenue: int, kwh: Decimal, percent: Decimal) -> None:
    part, energy = shares(revenue, kwh, percent, Decimal())
    assert 0 <= part <= revenue
    assert energy == 0
