"""Guests pay what their session costs, once, and never more than they have agreed to."""

import json
import random
import time
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text

from chargeweave import cashier
from chargeweave.cashier import Cashier
from chargeweave.database import Sessions
from chargeweave.pretend_stripe import Book, PretendSettings, create_app, fee_on
from chargeweave.stripe import Stripe, sign

from .test_costs import EUR, PRICES, add_prices, bill, end, news, start
from .test_ledger import get
from .test_recorder import Bench, at, bench
from .test_stripe import KEY, Line, open_page, pay

__all__ = ["bench"]


# Standing there without charging costs 2 euros of 12.35, and a late reading makes it less.
HALF_AN_HOUR_IDLE = (news(60, 20_980, 1), end(90, 21_000, 4))
LATE = news(72, 21_000, 2)


class Desk:
    """The stand-in for Stripe, and the server's side of it."""

    def __init__(self, bench: Bench) -> None:
        self.bench = bench
        app = create_app(PretendSettings(key=SecretStr(KEY)))
        self.book: Book = app.state.book
        self.line = Line(TestClient(app, follow_redirects=False))
        self.stripe = Stripe(self.line.send)

    def begin(self, reserved: int = 5000, currency: str = "EUR") -> str:
        """A guest who has come to Stripe's page."""
        with self.bench.owner.begin() as db:
            payment_id = db.scalar(
                text(
                    "INSERT INTO payments (organisation_id, site_id, site, station_id, station,"
                    " evse, currency, reserved, expires_at, look_at, token_hash)"
                    " SELECT stations.organisation_id, sites.id, sites.name, stations.id,"
                    " stations.name, 1, :currency, :reserved, now() + interval '31 minutes', now(),"
                    " 'x'"
                    " FROM stations JOIN sites ON sites.id = site_id RETURNING payments.id"
                ),
                {"currency": currency, "reserved": reserved},
            )
        assert isinstance(payment_id, UUID)

        async def work(_: Sessions) -> None:
            self.page = await open_page(self.stripe, payment_id, amount=reserved, currency=currency)

        self.bench.api.in_server(work)
        self.change("reference = :reference", reference=self.page.reference)
        return str(payment_id)

    def change(self, what: str, **values: Any) -> None:
        with self.bench.owner.begin() as db:
            db.execute(text(f"UPDATE payments SET {what}"), values)

    def reserve(self, reserved: int = 5000) -> None:
        """A guest who has paid, and whose car charges now."""
        self.begin(reserved)
        self.change("session_id = (SELECT id FROM charging_sessions)")
        pay(self.line, self.page)
        self.work()
        assert self.payment()["state"] == "reserved"

    def work(self, rounds: int = 3) -> None:
        async def look(sessions: Sessions) -> None:
            await Cashier(sessions, self.stripe).look()

        for _ in range(rounds):
            self.bench.api.in_server(look)

    def hurry(self) -> None:
        """Whatever has to wait doesn't have to any more."""
        self.change("look_at = now() WHERE look_at IS NOT NULL")

    def payment(self) -> dict[str, Any]:
        [found] = get(self.bench, "/payments")
        return dict(found)

    def money(self) -> tuple[str, int, int]:
        found = self.payment()
        return found["state"], found["captured"], found["refunded"]

    def at_stripe(self) -> tuple[int, int]:
        """What it has taken and given back, all in all."""
        taken = sum(one["amount_received"] for one in self.book.all("payment_intent"))
        return taken, sum(one["amount"] for one in self.book.all("refund"))

    def balances(self) -> dict[str, int]:
        found = get(self.bench, "/ledger/balances")
        return {one["account"]: one["amount"] for one in found if one["amount"]}


@pytest.fixture
def desk(bench: Bench) -> Desk:
    return Desk(bench)


def test_a_guest_pays_what_the_session_costs(desk: Desk) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(news(20, 10_000, 1))
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("reserved", 0, 0)
    desk.bench.report(end(30, 11_000, 2))
    bill(desk.bench)
    desk.work()

    fee = fee_on(535)
    assert desk.money() == ("captured", 535, 0)
    assert desk.payment()["fee"] == fee
    assert desk.at_stripe() == (535, 0)
    assert desk.balances() == {"provider": 535 - fee, "fees": fee, "revenue": -450, "tax": -85}
    paid, charged = get(desk.bench, "/ledger")
    assert (paid["kind"], paid["total"], paid["revenue"], paid["fee"]) == ("payment", -535, 0, fee)
    assert charged["kind"] == "session"
    [session] = desk.bench.sessions()
    assert paid["session_id"] == desk.payment()["session_id"] == session["id"]
    # Being paid is no revenue once more.
    [month] = get(desk.bench, f"/revenue?year={time.localtime().tm_year}")
    assert (month["sessions"], month["total"]) == (1, 535)


def test_never_more_than_was_reserved(desk: Desk) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve(500)
    desk.bench.report(end(30, 11_000, 2))
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("captured", 500, 0)
    # The rest stays open, for everyone to see.
    assert desk.balances()["drivers"] == 35


@pytest.mark.parametrize("cents", [0, 0.49])
def test_nothing_is_taken_for_next_to_nothing(desk: Desk, cents: float) -> None:
    parts = [{"kind": "start", "price": cents}] if cents else []
    add_prices(desk.bench, {**EUR, "parts": parts}, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(end(30, 1000, 1))
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("released", 0, 0)
    assert desk.at_stripe() == (0, 0)


def test_without_prices_everything_is_released(desk: Desk) -> None:
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(end(30, 11_000, 1))
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("released", 0, 0)
    assert desk.balances() == {}


def test_too_much_is_given_back_and_too_little_is_not_asked_for(desk: Desk) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(*HALF_AN_HOUR_IDLE)
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("captured", 1235, 0)

    desk.bench.report(LATE)
    bill(desk.bench)
    desk.work()
    cost = desk.bench.sessions()[0]["cost"]["amount"]
    assert cost < 1235
    assert desk.money() == ("captured", 1235, 1235 - cost)
    assert desk.at_stripe() == (1235, 1235 - cost)
    assert "drivers" not in desk.balances()
    kinds = [(one["kind"], one["total"]) for one in get(desk.bench, "/ledger")]
    assert kinds[0] == ("refund", 1235 - cost)

    # One more, and it costs more again.
    desk.bench.report(news(61, 21_000, 3))
    bill(desk.bench)
    desk.work()
    assert desk.bench.sessions()[0]["cost"]["amount"] > cost
    assert desk.money() == ("captured", 1235, 1235 - cost)


def test_a_result_that_comes_while_the_first_is_being_taken(desk: Desk) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(*HALF_AN_HOUR_IDLE)
    bill(desk.bench)
    # The capture is ordered, but not done yet.
    desk.bench.report(LATE)
    bill(desk.bench)
    desk.work()
    cost = desk.bench.sessions()[0]["cost"]["amount"]
    assert desk.money() == ("captured", 1235, 1235 - cost)


def test_whatever_breaks_it_happens_once(desk: Desk) -> None:
    """The line to Stripe breaks at random, and Stripe forgets what it was asked before."""
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    chance = random.Random(10)  # noqa: S311  # no secret
    desk.line.cut = lambda method, path: chance.choice(["before", "after", "after", None])
    desk.bench.report(*HALF_AN_HOUR_IDLE)
    bill(desk.bench)

    def until_quiet() -> None:
        for _ in range(300):
            desk.hurry()
            desk.work(1)
            with desk.book.step():
                desk.book._db.execute("DELETE FROM answers")
            with desk.bench.owner.connect() as db:
                if not db.scalar(text("SELECT count(*) FROM payments WHERE look_at IS NOT NULL")):
                    return
        pytest.fail("it never got through")

    until_quiet()
    desk.bench.report(LATE)
    bill(desk.bench)
    until_quiet()
    given = 1235 - desk.bench.sessions()[0]["cost"]["amount"]
    assert desk.money() == ("captured", 1235, given)
    assert desk.at_stripe() == (1235, given)
    assert len(get(desk.bench, "/ledger")) == 5  # two results, the first taken back, two payments
    assert "drivers" not in desk.balances()


def test_a_server_that_dies_before_it_has_written_it_down(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(end(30, 11_000, 1))
    bill(desk.bench)

    async def die(*_: Any) -> None:
        raise RuntimeError("the power is gone")

    with monkeypatch.context() as broken:
        broken.setattr(cashier, "book_payment", die)
        desk.work()
    assert desk.at_stripe() == (535, 0)
    assert desk.money() == ("reserved", 0, 0)
    desk.work()  # still leased to the dead one
    assert desk.money() == ("reserved", 0, 0)
    desk.hurry()
    desk.work()
    assert desk.money() == ("captured", 535, 0)
    assert desk.at_stripe() == (535, 0)


def test_a_reservation_that_has_run_out(desk: Desk) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.book.expire(time.time() + 8 * 24 * 3600)
    desk.bench.report(end(30, 11_000, 1))
    bill(desk.bench)
    desk.work()
    assert desk.money() == ("failed", 0, 0)
    assert "nothing is reserved any more" in desk.payment()["problem"]
    assert desk.balances()["drivers"] == 535


def test_a_guest_who_goes_away(desk: Desk) -> None:
    desk.begin()
    desk.work()
    assert desk.payment()["state"] == "open"
    desk.book.expire(time.time() + 1900)
    desk.hurry()
    desk.work()
    assert desk.payment()["state"] == "expired"


def test_a_page_that_nobody_knows(desk: Desk) -> None:
    desk.begin()
    desk.change("reference = NULL, expires_at = now()")
    desk.work()
    assert desk.payment()["state"] == "expired"


def tell(desk: Desk, body: bytes, signature: str) -> int:
    client = desk.bench.api._client
    headers = {"Stripe-Signature": signature}
    path = "/payments/stripe-events"
    return client.post(path, content=body, headers=headers).status_code


def test_stripe_tells_that_someone_has_paid(desk: Desk) -> None:
    app = desk.bench.api._app
    payment_id = desk.begin()
    desk.work()  # nothing yet, and it looks again only in a minute
    pay(desk.line, desk.page)
    event = {"data": {"object": {"metadata": {"payment": payment_id}}}}
    body = json.dumps(event).encode()
    now = int(time.time())

    # Without a secret nobody is believed, whatever they sign with.
    assert tell(desk, body, sign("", body, now)) == 400
    app.state.stripe_webhook_secret = "whsec"
    assert tell(desk, body, sign("wrong", body, now)) == 400
    assert tell(desk, body, "") == 400
    desk.work()
    assert desk.payment()["state"] == "open"

    for _ in range(3):
        assert tell(desk, body, sign("whsec", body, now)) == 204
    desk.work()
    # It was paid, but the station isn't connected.
    assert desk.payment()["state"] == "released"

    for other in (b"{}", b'{"data": {"object": {"metadata": {"payment": "x"}}}}', b"[]"):
        assert tell(desk, other, sign("whsec", other, now)) == 204
    assert tell(desk, b"x" * 1_000_001, "") == 413


def test_an_organisation_with_payments_can_be_deleted(desk: Desk) -> None:
    add_prices(desk.bench, PRICES, at(-60))
    desk.bench.report(start())
    desk.reserve()
    desk.bench.report(end(30, 11_000, 1))
    bill(desk.bench)
    desk.work()
    with desk.bench.owner.begin() as db:
        db.execute(text("DELETE FROM organisations"))
        assert db.scalar(text("SELECT count(*) FROM payment_orders")) == 0
