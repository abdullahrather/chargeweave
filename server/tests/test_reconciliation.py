"""Stripe's own books against the ledger: what differs is found, whatever led to it."""

import json
import logging
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import text

from chargeweave.database import Sessions
from chargeweave.pretend_stripe import fee_on
from chargeweave.reconciliation import Reader
from chargeweave.stripe import NotNow, Stripe

from .test_costs import PRICES, add_prices, bill, end, start
from .test_ledger import get
from .test_payments import HALF_AN_HOUR_IDLE, LATE, Desk, desk
from .test_recorder import at, bench

__all__ = ["bench", "desk"]


class Office:
    """Someone who compares the books."""

    def __init__(self, desk: Desk) -> None:
        self.desk = desk
        with desk.bench.owner.begin() as db:
            db.execute(
                text(
                    "UPDATE provider_reading SET next_at = now(),"
                    " read_until = now() - interval '1 day'"
                )
            )

    def read(self, *, again: bool = True) -> None:
        """As if the last time was long ago, and as if what was booked just now wasn't fresh."""

        async def look(sessions: Sessions) -> None:
            await Reader(sessions, self.desk.stripe).look()

        if again:
            self.sql("UPDATE provider_reading SET next_at = now()")
        self.desk.bench.api.in_server(look)
        self.sql("UPDATE provider_reading SET read_until = read_until + interval '6 minutes'")

    def sql(self, what: str) -> None:
        with self.desk.bench.owner.begin() as db:
            db.execute(text(what))

    def found(self) -> dict[str, Any]:
        return dict(get(self.desk.bench, "/payments/reconciliation"))

    def differences(self) -> list[tuple[int, int, str | None]]:
        found = self.found()
        assert found["differing"] == len(found["differences"])
        return [(one["provider"], one["ledger"], one["last"]) for one in found["differences"]]

    def stripe_books(self, kind: str, amount: int, fee: int, source: Mapping[str, Any]) -> None:
        """Something that nobody asked for here."""
        with self.desk.book.step():
            self.desk.book.add(
                "txn",
                "balance_transaction",
                amount=amount,
                fee=fee,
                net=amount - fee,
                currency="eur",
                exchange_rate=None,
                type=kind,
                source=source["id"],
                # Later than what it is about, which may have happened in this very second.
                created=int(time.time()) + 1,
            )


@pytest.fixture
def office(desk: Desk) -> Office:
    return Office(desk)


def charge(desk: Desk) -> int:
    """A guest who has paid 5.35 euros. Returns what lies with Stripe then."""
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(end(30, 11_000, 2))
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("captured", 535, 0)
    return 535 - fee_on(535)


def test_both_say_the_same(office: Office) -> None:
    assert office.found()["payments"] == 0
    net = charge(office.desk)
    office.read()
    found = office.found()
    assert (found["payments"], found["differing"], found["differences"]) == (1, 0, [])
    assert found["sums"] == [{"currency": "EUR", "provider": net, "ledger": net}]
    # Reading it again changes nothing.
    office.read()
    assert office.found()["sums"] == found["sums"]


def test_with_a_refund(office: Office) -> None:
    desk = office.desk
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(*HALF_AN_HOUR_IDLE)
    bill(desk.bench)
    desk.work()
    desk.bench.report(LATE)
    bill(desk.bench)
    desk.work()
    assert desk.payment()["refunded"] > 0
    office.read()
    [both] = office.found()["sums"]
    assert both["provider"] == both["ledger"] == desk.balances()["provider"]


def test_a_refund_that_fails_later(office: Office) -> None:
    test_with_a_refund(office)
    desk = office.desk
    [given] = desk.book.all("refund")
    office.stripe_books("refund_failure", given["amount"], 0, given)
    office.read()
    ledger = desk.balances()["provider"]
    assert office.differences() == [(ledger + given["amount"], ledger, "refund_failure")]


def test_money_given_back_on_stripes_website(office: Office) -> None:
    net = charge(office.desk)
    [intent] = office.desk.book.all("payment_intent")
    # It knows neither the order nor the payment, only what was paid.
    with office.desk.book.step():
        given = office.desk.book.add(
            "re", "refund", amount=100, currency="eur", payment_intent=intent["id"], metadata={}
        )
    office.stripe_books("refund", -100, 0, given)
    office.read()
    assert office.differences() == [(net - 100, net, "refund")]


def test_what_stripe_doesnt_know(office: Office, monkeypatch: pytest.MonkeyPatch) -> None:
    net = charge(office.desk)
    monkeypatch.setattr(office.desk.book, "all", lambda kind: [])
    office.read()
    assert office.differences() == [(0, net, None)]
    [difference] = office.found()["differences"]
    assert difference["session_id"] == office.desk.payment()["session_id"]


def test_what_was_booked_just_now_can_wait(office: Office) -> None:
    charge(office.desk)

    async def look(sessions: Sessions) -> None:
        await Reader(sessions, office.desk.stripe).look()

    office.desk.bench.api.in_server(look)
    assert office.found()["payments"] == 0


def test_an_order_under_way_is_no_difference(office: Office) -> None:
    charge(office.desk)
    office.read()
    office.sql(
        "INSERT INTO payment_orders (organisation_id, payment_id, kind, amount)"
        " SELECT organisation_id, id, 'refund', 1 FROM payments"
    )
    assert office.found()["payments"] == 0


def test_each_hour_and_only_once(office: Office) -> None:
    charge(office.desk)
    office.read()
    asked = len(office.desk.line.asked)
    office.read(again=False)
    assert len(office.desk.line.asked) == asked


def test_if_stripe_doesnt_answer(office: Office) -> None:
    net = charge(office.desk)
    before = office.found()["read_until"]
    office.desk.line.cut = lambda method, path: "before" if "balance" in path else None
    with pytest.raises(NotNow):
        office.read()
    assert office.found()["read_until"] == before
    office.desk.line.cut = lambda method, path: None
    office.read()
    assert office.found()["sums"][0]["provider"] == net


def test_a_payment_that_isnt_here(office: Office, caplog: pytest.LogCaptureFixture) -> None:
    charge(office.desk)
    office.sql("DELETE FROM payments")
    with caplog.at_level(logging.ERROR):
        office.read()
    assert "535 hundredths" in caplog.text
    assert office.found()["payments"] == 0


@pytest.mark.anyio
async def test_all_pages_and_only_what_is_ours() -> None:
    ours, asked = uuid4(), []

    def booked(number: int, **source: Any) -> dict[str, Any]:
        return {
            "id": f"txn_{number}",
            "created": int(time.time()) - number,
            "type": "charge",
            "amount": 1080,
            "fee": 54,
            "currency": "usd",
            "exchange_rate": 1.08,
            "source": {"id": f"ch_{number}", "currency": "eur", "amount": 5000} | source,
        }

    pages = [
        [
            booked(1, amount_captured=1001, metadata={"payment": str(ours)}),
            booked(2, metadata={}),
            booked(3, metadata={"payment": "of another program"}),
        ],
        [booked(4) | {"source": None}, booked(5) | {"source": "po_1"}],
        [booked(6, amount=1000, metadata={"payment": str(ours)}) | {"amount": -1080, "fee": 0}],
    ]

    def send(
        method: str, path: str, fields: Mapping[str, str], once: str | None
    ) -> tuple[int, bytes]:
        asked.append(fields.get("starting_after"))
        page = pages[len(asked) - 1]
        body = {"data": page, "has_more": len(asked) < len(pages)}
        return 200, json.dumps(body).encode()

    found = [one async for page in Stripe(send).entries(datetime.now(UTC)) for one in page]
    assert asked == [None, "txn_3", "txn_5"]
    # The account is in dollars, but the payment in euros.
    assert [(one.id, one.amount, one.fee) for one in found] == [
        ("txn_1", 1001, 50),
        ("txn_6", -1000, 0),
    ]
