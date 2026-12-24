"""stripe.py against the stand-in: what it asks for, and what it makes of the answers."""

import json
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from chargeweave.pretend_stripe import HOLDS, Book, PretendSettings, create_app, fee_on
from chargeweave.stripe import Checkout, Known, NotNow, Refused, Send, Stripe, is_signed, sign

pytestmark = pytest.mark.anyio

KEY = "sk_test_of_the_tests"
PAYMENT = UUID("01940000-0000-7000-8000-000000000001")

type Break = Callable[[str, str], str | None]


class Line:
    """The way to the stand-in, which can be cut before or after it has heard."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.asked: list[tuple[str, str]] = []
        self.cut: Break = lambda method, path: None

    def send(
        self, method: str, path: str, fields: Mapping[str, str], once: str | None
    ) -> tuple[int, bytes]:
        self.asked.append((method, path))
        cut = self.cut(method, path)
        if cut == "before":
            raise ConnectionResetError
        answer = self.client.request(
            method,
            path,
            params=dict(fields) if method == "GET" else None,
            data=dict(fields) if method == "POST" else None,
            headers={"Authorization": f"Bearer {KEY}"}
            | ({"Idempotency-Key": once} if once else {}),
        )
        if cut == "after":
            raise TimeoutError
        return answer.status_code, answer.content


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def app() -> FastAPI:
    # Without its lifespan: the tests say when time passes.
    return create_app(PretendSettings(key=SecretStr(KEY)))


@pytest.fixture
def book(app: FastAPI) -> Book:
    found: Book = app.state.book
    return found


@pytest.fixture
def line(app: FastAPI) -> Line:
    return Line(TestClient(app, follow_redirects=False))


async def open_page(stripe: Stripe, payment_id: UUID = PAYMENT, **changes: Any) -> Checkout:
    fields: dict[str, Any] = {
        "amount": 5000,
        "currency": "EUR",
        "name": "Charging at <Leine> Quay",
        "language": "de",
        "until": datetime.now(UTC) + timedelta(minutes=31),
        "paid_url": "http://localhost:3000/paid",
        "back_url": "http://localhost:3000/back",
    }
    return await stripe.open(payment_id, **fields | changes)


def pay(line: Line, page: Checkout, card: str = "works") -> str:
    answer = line.client.post(page.url, data={"card": card})
    assert answer.status_code == 303
    return answer.headers["location"]


async def reserved(line: Line) -> tuple[Stripe, str]:
    stripe = Stripe(line.send)
    page = await open_page(stripe)
    assert pay(line, page) == "http://localhost:3000/paid"
    return stripe, page.reference


def count(book: Book, kind: str) -> int:
    return len(book.all(kind))


async def test_reserve_and_take_less(line: Line, book: Book) -> None:
    stripe = Stripe(line.send)
    page = await open_page(stripe)
    assert await stripe.look(page.reference) == Known("open")

    pay(line, page)
    known = await stripe.look(page.reference)
    assert (known.state, known.captured) == ("reserved", 0)

    taken = await stripe.capture(page.reference, 1234, uuid4())
    assert (taken.state, taken.captured, taken.fee) == ("captured", 1234, fee_on(1234))
    # The payment is named in all that Stripe tells of.
    assert book.all("payment_intent")[0]["metadata"] == {"payment": str(PAYMENT)}


async def test_the_page(line: Line) -> None:
    page = await open_page(Stripe(line.send))
    shown = line.client.get(page.url).text
    assert "50,00 EUR" in shown
    assert "Testzahlung" in shown
    assert "Charging at &lt;Leine&gt; Quay" in shown
    assert "{{" not in shown

    # A refused card leaves the page open for another one.
    again = pay(line, page, "refused")
    assert "abgelehnt." in line.client.get(again).text
    assert pay(line, page) == "http://localhost:3000/paid"
    # Pressing twice pays once.
    assert pay(line, page) == "http://localhost:3000/paid"


async def test_release(line: Line) -> None:
    stripe, reference = await reserved(line)
    order = uuid4()
    await stripe.release(reference, order)
    await stripe.release(reference, order)
    assert (await stripe.look(reference)).state == "released"
    with pytest.raises(Refused):
        await stripe.capture(reference, 100, uuid4())


async def test_release_before_the_guest_has_paid(line: Line) -> None:
    stripe = Stripe(line.send)
    page = await open_page(stripe)
    await stripe.release(page.reference, uuid4())
    assert (await stripe.look(page.reference)).state == "expired"
    assert "/pay/" in pay(line, page)
    assert (await stripe.look(page.reference)).state == "expired"


async def test_never_more_than_reserved(line: Line) -> None:
    stripe, reference = await reserved(line)
    with pytest.raises(Refused, match="amount_too_large"):
        await stripe.capture(reference, 5001, uuid4())
    assert (await stripe.look(reference)).state == "reserved"


@pytest.mark.parametrize("cut", ["before", "after"])
@pytest.mark.parametrize("forgotten", [False, True])
async def test_each_thing_happens_once(line: Line, book: Book, cut: str, forgotten: bool) -> None:
    """The line breaks before or after Stripe has heard, and its keys may be forgotten by then."""
    stripe = Stripe(line.send)

    def forget() -> None:
        if forgotten:
            with book.step():
                book._db.execute("DELETE FROM answers")

    async def broken_then_right(ending: str, work: Callable[[], Any]) -> None:
        line.cut = lambda method, path: cut if method == "POST" and path.endswith(ending) else None
        with pytest.raises(NotNow):
            await work()
        line.cut = lambda method, path: None
        forget()
        await work()
        forget()
        await work()

    page = await open_page(stripe)
    pay(line, page)
    order = uuid4()
    await broken_then_right("/capture", lambda: stripe.capture(page.reference, 3000, order))
    assert (await stripe.look(page.reference)).captured == 3000
    assert count(book, "balance_transaction") == 1

    first, second = uuid4(), uuid4()
    await broken_then_right("/refunds", lambda: stripe.refund(page.reference, 1000, first, PAYMENT))
    assert [one["amount"] for one in book.all("refund")] == [1000]
    # The same amount again, but it is another one.
    await broken_then_right(
        "/refunds", lambda: stripe.refund(page.reference, 1000, second, PAYMENT)
    )
    assert [one["amount"] for one in book.all("refund")] == [1000, 1000]
    with pytest.raises(Refused):
        await stripe.refund(page.reference, 1001, uuid4(), PAYMENT)


async def test_opening_again_gives_the_same_page(line: Line, book: Book) -> None:
    stripe = Stripe(line.send)
    until = datetime.now(UTC) + timedelta(minutes=31)
    line.cut = lambda method, path: "after"
    with pytest.raises(NotNow):
        await open_page(stripe, until=until)
    line.cut = lambda method, path: None
    first = await open_page(stripe, until=until)
    assert await open_page(stripe, until=until) == first
    assert count(book, "checkout.session") == 1


async def test_what_stripe_does_by_itself(line: Line, book: Book) -> None:
    stripe = Stripe(line.send)
    forgotten = await open_page(stripe)
    book.expire(time.time() + 1700)
    assert (await stripe.look(forgotten.reference)).state == "open"
    book.expire(time.time() + 1900)
    assert (await stripe.look(forgotten.reference)).state == "expired"

    held = await open_page(stripe, uuid4())
    pay(line, held)
    book.expire(time.time() + HOLDS - 60)
    assert (await stripe.look(held.reference)).state == "reserved"
    book.expire(time.time() + HOLDS)
    assert (await stripe.look(held.reference)).state == "released"


async def test_wrong_key(app: FastAPI) -> None:
    def send(*_: Any) -> tuple[int, bytes]:
        answer = TestClient(app).get("/v1/refunds", params={"payment_intent": "pi"})
        return answer.status_code, answer.content

    # Not refused for good: whoever runs the server can put the key right.
    with pytest.raises(NotNow, match="401"):
        await Stripe(send).look("cs_test")


def answering(*answers: Any) -> Send:
    left = list(answers)
    return lambda *_: (200, json.dumps(left.pop(0)).encode())


def taken(balance: Any) -> dict[str, Any]:
    return {
        "status": "complete",
        "payment_intent": {
            "id": "pi_1",
            "status": "succeeded",
            "currency": "eur",
            "amount_received": 2000,
            "latest_charge": {"balance_transaction": balance},
        },
    }


async def test_fee_that_comes_later() -> None:
    with pytest.raises(NotNow):
        await Stripe(answering(taken(None))).capture("cs_1", 2000, uuid4())
    known = taken({"currency": "eur", "fee": 55, "exchange_rate": None})
    assert (await Stripe(answering(known)).capture("cs_1", 2000, uuid4())).fee == 55


async def test_fee_in_another_currency() -> None:
    known = taken({"currency": "chf", "fee": 52, "exchange_rate": 0.94})
    assert (await Stripe(answering(known)).look("cs_1")).fee == 55


async def test_answers_that_are_none() -> None:
    for status, body in ((502, b"<html>"), (500, b'{"error": {}}'), (429, b'{"error": {}}')):
        with pytest.raises(NotNow):
            await Stripe(lambda *_, s=status, b=body: (s, b)).look("cs_1")


def test_signatures() -> None:
    body = b'{"id": "evt_1"}'
    right = sign("whsec", body, 1000)
    assert is_signed("whsec", right, body, 1300)
    assert not is_signed("whsec", right, body, 1301)
    assert not is_signed("other", right, body, 1000)
    assert not is_signed("whsec", right, body + b" ", 1000)
    # While the secret is being replaced there are two, and v0 never counts.
    signature = right.partition("v1=")[2]
    assert is_signed("whsec", f"t=1000,v1=00,v1={signature},new=1", body, 1000)
    assert not is_signed("whsec", f"t=1000,v0={signature}", body, 1000)
    for wrong in ("", "t=", "t=x,v1=y", f"v1={signature}", "t=1000", "t=²,v1=ü"):
        assert not is_signed("whsec", wrong, body, 1000)


async def test_events_are_told_until_someone_listens(
    line: Line, book: Book, monkeypatch: pytest.MonkeyPatch
) -> None:
    await reserved(line)
    told: list[str] = []
    listening = False

    def post(body: bytes) -> bool:
        told.append(json.loads(body)["type"])
        return listening

    monkeypatch.setattr(book, "_post", post)
    now = time.time() + 1
    book.deliver(now)
    book.deliver(now)
    names = {"payment_intent.amount_capturable_updated", "checkout.session.completed"}
    assert (set(told), len(told)) == (names, 2)
    listening = True
    book.deliver(now + 3)
    book.deliver(now + 100)
    assert len(told) == 4
