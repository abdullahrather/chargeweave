"""The ledger always adds up, and never forgets anything."""

import csv
import io
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from .test_costs import EUR, PRICES, add_prices, bill, end, news, start
from .test_isolation import app_db, enter
from .test_recorder import Bench, at, bench

__all__ = ["app_db", "bench"]

THIS_MONTH = f"{datetime.now(UTC):%Y-%m}"


def get(bench: Bench, path: str) -> Any:
    status, found = bench.api.call(
        "GET", f"/organisations/{bench.organisation}{path}", token=bench.token
    )
    assert status == 200, found
    return found


def booked(bench: Bench, query: str = "") -> list[tuple[int, int, int, bool]]:
    return [
        (one["total"], one["revenue"], one["tax"], one["takes_back"] is not None)
        for one in get(bench, f"/ledger{query}")
    ]


def test_what_a_session_costs_is_booked_once(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), news(30, 11_000, 1))
    bill(bench)
    assert booked(bench) == []
    bench.report(end(30, 11_000, 2))
    bill(bench)
    # The end once more, as after a lost answer.
    bench.report(end(30, 11_000, 2))
    bill(bench)
    assert booked(bench) == [(535, 450, 85, False)]
    [transaction] = get(bench, "/ledger")
    [session] = bench.sessions()
    assert (transaction["session_id"], transaction["station"]) == (session["id"], "One")
    assert get(bench, "/ledger/balances") == [
        {"currency": "EUR", "account": "drivers", "amount": 535},
        {"currency": "EUR", "account": "revenue", "amount": -450},
        {"currency": "EUR", "account": "tax", "amount": -85},
    ]


def test_another_result_takes_the_first_one_back(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), end(90, 21_000, 2))
    bill(bench)
    bench.report(news(60, 21_000, 1))
    bill(bench)
    assert booked(bench) == [
        (1235, 1038, 197, False),
        (-1035, -870, -165, True),
        (1035, 870, 165, False),
    ]
    new, back, old = get(bench, "/ledger")
    assert back["takes_back"] == old["id"]
    assert [one["taken_back"] for one in (new, back, old)] == [False, False, True]
    [month] = get(bench, f"/revenue?year={THIS_MONTH[:4]}")
    assert (month["month"], month["sessions"], month["total"]) == (THIS_MONTH, 1, 1235)
    assert month["tax"] == 197


def test_another_reading_without_another_price_books_nothing(bench: Bench) -> None:
    add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": 0.5}]}, at(-60))
    bench.report(start(), end(90, 21_000, 2))
    bill(bench)
    bench.report(news(60, 21_000, 1))
    bill(bench)
    assert booked(bench) == [(1000, 840, 160, False)]


def test_nothing_is_booked_for_what_costs_nothing(bench: Bench) -> None:
    add_prices(bench, {**EUR, "parts": []}, at(-60))
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    assert bench.sessions()[0]["cost"] == {"currency": "EUR", "amount": 0}
    assert booked(bench) == []


def test_it_stays_when_the_station_is_deleted(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    path = f"/organisations/{bench.organisation}/stations/{bench.station}"
    assert bench.api.call("DELETE", path, token=bench.token)[0] == 204
    [transaction] = get(bench, "/ledger")
    assert (transaction["session_id"], transaction["station"]) == (None, "One")
    assert transaction["total"] == 535


def test_it_can_be_searched_and_turned_over(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    for number in range(3):
        name, minute = str(number), number * 60
        bench.report(start(name, minute), end(minute + 30, 11_000 + number * 1000, 1, name))
        bill(bench)
    everything = [one["id"] for one in get(bench, "/ledger")]
    assert len(everything) == 3
    page = [one["id"] for one in get(bench, f"/ledger?limit=2&before={everything[0]}")]
    assert page == everything[1:]
    assert len(booked(bench, "?q=harb")) == 3
    assert booked(bench, "?q=%25") == []
    assert len(booked(bench, f"?month={THIS_MONTH}")) == 3
    assert booked(bench, "?month=2020-12") == []
    session = bench.sessions()[0]["id"]
    assert [total for total, *_ in booked(bench, f"?session_id={session}")] == [635]
    assert booked(bench, f"?site_id={uuid4()}") == []


def test_a_month_as_a_table(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    with bench.owner.begin() as db:
        db.execute(text("UPDATE sites SET name = '=1+1'"))
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    [row] = csv.DictReader(io.StringIO(get(bench, f"/ledger/export?month={THIS_MONTH}")))
    assert (row["total"], row["revenue"], row["tax"]) == ("5.35", "4.50", "0.85")
    # No formula for a spreadsheet.
    assert row["site"] == "'=1+1"


def test_the_export_for_accounting(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    path = f"/ledger/export?month={THIS_MONTH}&lines=accounts"
    rows = list(csv.DictReader(io.StringIO(get(bench, path))))
    assert [(one["account"], one["debit"], one["credit"]) for one in rows] == [
        ("drivers", "5.35", "0.00"),
        ("tax", "0.00", "0.85"),
        ("revenue", "0.00", "4.50"),
    ]
    [booked] = get(bench, "/ledger")
    assert {one["id"] for one in rows} == {booked["id"]}


# What the database itself makes sure of, whatever the server does.

TRANSACTION = text(
    "INSERT INTO ledger_transactions (id, organisation_id, session_id, cost_id, charged_at,"
    " site_id, site, station, currency) VALUES (:id, :organisation, uuidv7(), uuidv7(), now(),"
    " uuidv7(), 'x', 'x', 'EUR')"
)
ENTRY = text(
    "INSERT INTO ledger_entries (organisation_id, transaction_id, account, amount)"
    " VALUES (:organisation, :id, :account, :amount)"
)


def write(db: Connection, organisation: str, *entries: tuple[str, int]) -> UUID:
    transaction = uuid4()
    ids = {"id": transaction, "organisation": organisation}
    with db.begin():
        enter(db, organisation)
        db.execute(TRANSACTION, ids)
        for account, amount in entries:
            db.execute(ENTRY, {**ids, "account": account, "amount": amount})
    return transaction


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [("drivers", 100)],
        [("drivers", 100), ("revenue", -99)],
        [("drivers", 100), ("revenue", -80), ("tax", -19)],
    ],
)
def test_the_database_wants_every_booking_to_add_up(
    bench: Bench, app_db: Connection, entries: list[tuple[str, int]]
) -> None:
    with pytest.raises(DBAPIError, match="does not add up to zero"):
        write(app_db, bench.organisation, *entries)


def test_the_database_refuses_changes(bench: Bench, app_db: Connection) -> None:
    organisation = bench.organisation
    done = write(app_db, organisation, ("drivers", 100), ("revenue", -100))
    for statement, reason in (
        ("UPDATE ledger_entries SET amount = 1", "permission denied"),
        ("DELETE FROM ledger_entries", "permission denied"),
        ("UPDATE ledger_transactions SET site = 'y'", "permission denied"),
        ("DELETE FROM ledger_transactions", "permission denied"),
        (
            "INSERT INTO ledger_entries SELECT organisation_id, id, 'tax', 5"
            " FROM ledger_transactions",
            "together with their transaction",
        ),
    ):
        with app_db.begin(), pytest.raises(DBAPIError, match=reason):
            enter(app_db, organisation)
            app_db.execute(text(statement))
    # Not even as the one who owns the tables.
    with bench.owner.begin() as db, pytest.raises(DBAPIError, match="never changed"):
        db.execute(
            text("UPDATE ledger_entries SET amount = 1 WHERE transaction_id = :id"), {"id": done}
        )


def test_the_database_books_each_result_once(bench: Bench, app_db: Connection) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    again = text(
        "INSERT INTO ledger_transactions (organisation_id, session_id, cost_id, charged_at,"
        " site_id, site, station, currency) SELECT organisation_id, session_id, cost_id,"
        " charged_at, site_id, site, station, currency FROM ledger_transactions"
    )
    with app_db.begin(), pytest.raises(DBAPIError, match="cost_id_idx"):
        enter(app_db, bench.organisation)
        app_db.execute(again)
