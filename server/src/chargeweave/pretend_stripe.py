"""Stands in for Stripe on a developer's computer, so that paying can be tried without an account.

It knows only what stripe.py asks for, in the same words. No money moves and no card is asked for.
Run it with `uvicorn --factory chargeweave.pretend_stripe:create_app`.
"""

import asyncio
import contextlib
import json
import logging
import secrets
import sqlite3
import threading
import time
import urllib.request
from collections.abc import AsyncIterator, Callable, Iterator
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from chargeweave.stripe import sign

log = logging.getLogger(__name__)

# How long a reservation holds, in seconds.
HOLDS = 7 * 24 * 3600
# How long it goes on telling the server of something, in seconds.
TELLS = 3600

PAGE = (Path(__file__).parent / "pretend_stripe.html").read_text()
WORDS = {
    "en": {
        "test": "Test payment, no real money",
        "reserve": "Reserve",
        "explain": "Only what you use is charged. The rest is released.",
        "works": "Pay with a card that works",
        "refused": "Pay with a card that is refused",
        "back": "Back",
        "declined": "The card was refused. Try another one.",
        "over": "This page has expired.",
    },
    "de": {
        "test": "Testzahlung, kein echtes Geld",
        "reserve": "Reservieren",
        "explain": "Berechnet wird nur, was Sie verbrauchen. Der Rest wird freigegeben.",
        "works": "Mit einer Karte zahlen, die funktioniert",
        "refused": "Mit einer Karte zahlen, die abgelehnt wird",
        "back": "Zurück",
        "declined": "Die Karte wurde abgelehnt. Bitte versuchen Sie eine andere.",
        "over": "Diese Seite ist abgelaufen.",
    },
}

type Object = dict[str, Any]


class PretendSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PRETEND_STRIPE_")

    # Where browsers reach it.
    url: str = "http://localhost:8402"
    file: str = ":memory:"
    key: SecretStr = SecretStr("sk_test_pretend")
    # Where the server hears of what has happened, and how it knows that it is true.
    webhook_url: str = ""
    webhook_secret: SecretStr = SecretStr("whsec_pretend")


class Wrong(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status = status
        self.body = {"error": {"type": "invalid_request_error", "code": code, "message": message}}


class Book:
    """Everything that it knows, one step at a time."""

    def __init__(self, settings: PretendSettings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._db = sqlite3.connect(settings.file, check_same_thread=False, autocommit=False)
        with self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS objects "
                "(id TEXT PRIMARY KEY, kind TEXT, number INTEGER, json TEXT)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, asked TEXT, json TEXT)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS events "
                "(id TEXT PRIMARY KEY, body BLOB, tries INTEGER, next_at REAL)"
            )

    @contextlib.contextmanager
    def step(self) -> Iterator[None]:
        """All of it or nothing."""
        with self._lock, self._db:
            yield

    def once(self, key: str | None, asked: str, work: Callable[[], Object]) -> Object:
        """The same key gets the same answer, and the work is done one time."""
        with self.step():
            known = self._db.execute(
                "SELECT asked, json FROM answers WHERE key = ?", (key,)
            ).fetchone()
            if known:
                if known[0] != asked:
                    raise Wrong(400, "idempotency_error", "This key was used for something else.")
                return dict(json.loads(known[1]))
            answer = work()
            if key:
                self._db.execute(
                    "INSERT INTO answers VALUES (?, ?, ?)", (key, asked, json.dumps(answer))
                )
            return answer

    def add(self, prefix: str, kind: str, **fields: Any) -> Object:
        number = self._db.execute("SELECT count(*) FROM objects").fetchone()[0]
        made: Object = {
            "id": f"{prefix}_{secrets.token_hex(12)}",
            "object": kind,
            "created": int(time.time()),
            "livemode": False,
        } | fields
        self._db.execute(
            "INSERT INTO objects VALUES (?, ?, ?, ?)", (made["id"], kind, number, json.dumps(made))
        )
        return made

    def get(self, kind: str, object_id: str) -> Object:
        found = self._db.execute(
            "SELECT json FROM objects WHERE id = ? AND kind = ?", (object_id, kind)
        ).fetchone()
        if not found:
            raise Wrong(404, "resource_missing", f"No such {kind}: {object_id}")
        return dict(json.loads(found[0]))

    def all(self, kind: str) -> list[Object]:
        """The newest first."""
        rows = self._db.execute(
            "SELECT json FROM objects WHERE kind = ? ORDER BY number DESC", (kind,)
        )
        return [json.loads(row[0]) for row in rows]

    def save(self, changed: Object, event: str | None = None) -> None:
        self._db.execute(
            "UPDATE objects SET json = ? WHERE id = ?", (json.dumps(changed), changed["id"])
        )
        if event:
            self.tell(event, changed)

    def tell(self, event: str, about: Object) -> None:
        event_id = f"evt_{secrets.token_hex(12)}"
        body = {
            "id": event_id,
            "object": "event",
            "created": int(time.time()),
            "type": event,
            "data": {"object": about},
        }
        self._db.execute(
            "INSERT INTO events VALUES (?, ?, 0, ?)",
            (event_id, json.dumps(body).encode(), time.time()),
        )

    # What Stripe does by itself.

    def expire(self, now: float) -> None:
        with self.step():
            for page in self.all("checkout.session"):
                if page["status"] == "open" and page["expires_at"] <= now:
                    self.save(page | {"status": "expired"}, "checkout.session.expired")
            for intent in self.all("payment_intent"):
                if intent["status"] == "requires_capture" and intent["created"] + HOLDS <= now:
                    self.cancel(intent)

    def cancel(self, intent: Object) -> Object:
        intent |= {"status": "canceled", "amount_capturable": 0}
        self.save(intent, "payment_intent.canceled")
        return intent

    def deliver(self, now: float) -> None:
        """Tells the server, and again later if it doesn't listen."""
        with self.step():
            due = self._db.execute(
                "SELECT id, body, tries FROM events WHERE next_at <= ? ORDER BY next_at LIMIT 100",
                (now,),
            ).fetchall()
        for event_id, body, tries in due:
            wait = 2 ** (tries + 1)
            if self._post(body) or wait > TELLS:
                change = "DELETE FROM events WHERE id = ?"
                values: tuple[Any, ...] = (event_id,)
            else:
                change = "UPDATE events SET tries = tries + 1, next_at = ? WHERE id = ?"
                values = (now + wait, event_id)
            with self.step():
                self._db.execute(change, values)

    def _post(self, body: bytes) -> bool:
        if not self._settings.webhook_url:
            return True
        secret = self._settings.webhook_secret.get_secret_value()
        request = urllib.request.Request(  # noqa: S310  # always the address from the settings
            self._settings.webhook_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Stripe-Signature": sign(secret, body, int(time.time())),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=5):  # noqa: S310
                return True
        except OSError as error:
            log.warning("the server didn't take an event: %r", error)
            return False


def fee_on(amount: int) -> int:
    """1.5 % and 25 cents, which is what Stripe takes for most cards from the EU."""
    return (amount * 15 + 500) // 1000 + 25


def create_app(settings: PretendSettings | None = None) -> FastAPI:
    settings = settings or PretendSettings()
    book = Book(settings)

    async def work() -> None:
        while True:
            try:
                await asyncio.to_thread(book.expire, time.time())
                await asyncio.to_thread(book.deliver, time.time())
            except Exception:  # it must go on
                log.exception("something was not done, trying again")
            await asyncio.sleep(0.5)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        working = asyncio.create_task(work())
        yield
        working.cancel()
        await asyncio.gather(working, return_exceptions=True)

    app = FastAPI(title="Pretend Stripe", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.book = book

    @app.exception_handler(Wrong)
    async def answer_wrong(_: Request, error: Exception) -> Response:
        assert isinstance(error, Wrong)  # noqa: S101  # for mypy
        return JSONResponse(error.body, error.status)

    @app.middleware("http")
    async def check_key(request: Request, call_next: Callable[[Request], Any]) -> Response:
        right = f"Bearer {settings.key.get_secret_value()}"
        given = request.headers.get("Authorization", "")
        if request.url.path.startswith("/v1/") and not secrets.compare_digest(
            given.encode(), right.encode()
        ):
            return JSONResponse({"error": {"type": "invalid_request_error", "code": None}}, 401)
        answer: Response = await call_next(request)
        return answer

    async def change(request: Request, work: Callable[[dict[str, str]], Object]) -> Object:
        asked = (await request.body()).decode()
        key = request.headers.get("Idempotency-Key")
        return await asyncio.to_thread(
            book.once, key, f"{request.url.path} {asked}", lambda: work(dict(parse_qsl(asked)))
        )

    @app.post("/v1/checkout/sessions")
    async def open_page(request: Request) -> Object:
        def work(fields: dict[str, str]) -> Object:
            page = book.add(
                "cs_test",
                "checkout.session",
                status="open",
                payment_status="unpaid",
                payment_intent=None,
                mode=fields["mode"],
                client_reference_id=fields.get("client_reference_id"),
                metadata=_map(fields, "metadata"),
                amount_total=int(fields["line_items[0][price_data][unit_amount]"]),
                currency=fields["line_items[0][price_data][currency]"],
                expires_at=int(fields["expires_at"]),
                success_url=fields["success_url"],
                cancel_url=fields["cancel_url"],
                locale=fields.get("locale", "en"),
            )
            if fields.get("payment_intent_data[capture_method]") != "manual":
                raise Wrong(400, "parameter_invalid", "Only capture_method=manual is known here.")
            if not 1795 <= page["expires_at"] - page["created"] <= 24 * 3600:
                raise Wrong(400, "parameter_invalid", "expires_at: 30 minutes to 24 hours")
            page["url"] = f"{settings.url}/pay/{page['id']}"
            # Not to be seen in Stripe's answers, but the page needs them.
            page["pretend"] = {
                "name": fields["line_items[0][price_data][product_data][name]"],
                "metadata": _map(fields, "payment_intent_data[metadata]"),
            }
            book.save(page)
            return page

        return await change(request, work)

    @app.get("/v1/checkout/sessions/{page_id}")
    def get_page(page_id: str, request: Request) -> Object:
        with book.step():
            page = book.get("checkout.session", page_id)
            wants = [value for name, value in request.query_params.items() if "expand" in name]
            if page["payment_intent"] and any(want.startswith("payment_intent") for want in wants):
                intent = book.get("payment_intent", page["payment_intent"])
                charge = book.get("charge", intent["latest_charge"])
                if charge["balance_transaction"]:
                    charge["balance_transaction"] = book.get(
                        "balance_transaction", charge["balance_transaction"]
                    )
                page["payment_intent"] = intent | {"latest_charge": charge}
            return page

    @app.post("/v1/checkout/sessions/{page_id}/expire")
    async def expire_page(page_id: str, request: Request) -> Object:
        def work(_: dict[str, str]) -> Object:
            page = book.get("checkout.session", page_id)
            if page["status"] != "open":
                raise Wrong(400, "invalid_state", "Only open pages can expire.")
            page["status"] = "expired"
            book.save(page, "checkout.session.expired")
            return page

        return await change(request, work)

    @app.get("/v1/payment_intents/{intent_id}")
    def get_intent(intent_id: str) -> Object:
        with book.step():
            return book.get("payment_intent", intent_id)

    @app.get("/v1/balance_transactions")
    def list_booked(request: Request, limit: int = 10, starting_after: str = "") -> Object:
        since = int(request.query_params.get("created[gte]", 0))
        with book.step():
            found = [one for one in book.all("balance_transaction") if one["created"] >= since]
            if starting_after:
                ids = [one["id"] for one in found]
                found = found[ids.index(starting_after) + 1 :]
            page = found[:limit]
            if "data.source" in request.query_params.values():
                for one in page:
                    kind = {"ch": "charge", "re": "refund"}[one["source"].partition("_")[0]]
                    one["source"] = book.get(kind, one["source"])
            return {"object": "list", "has_more": len(found) > limit, "data": page}

    @app.post("/v1/payment_intents/{intent_id}/capture")
    async def capture(intent_id: str, request: Request) -> Object:
        def work(fields: dict[str, str]) -> Object:
            intent = book.get("payment_intent", intent_id)
            if intent["status"] != "requires_capture":
                raise Wrong(400, "payment_intent_unexpected_state", f"It is {intent['status']}.")
            amount = int(fields.get("amount_to_capture") or intent["amount_capturable"])
            if not 0 < amount <= intent["amount_capturable"]:
                raise Wrong(400, "amount_too_large", "More than was reserved.")
            fee = fee_on(amount)
            booked = book.add(
                "txn",
                "balance_transaction",
                amount=amount,
                fee=fee,
                net=amount - fee,
                currency=intent["currency"],
                exchange_rate=None,
                type="charge",
                source=intent["latest_charge"],
            )
            charge = book.get("charge", intent["latest_charge"])
            charge |= {
                "captured": True,
                "amount_captured": amount,
                "balance_transaction": booked["id"],
            }
            book.save(charge, "charge.captured")
            intent |= {"status": "succeeded", "amount_received": amount, "amount_capturable": 0}
            book.save(intent, "payment_intent.succeeded")
            return intent

        return await change(request, work)

    @app.post("/v1/payment_intents/{intent_id}/cancel")
    async def cancel(intent_id: str, request: Request) -> Object:
        def work(_: dict[str, str]) -> Object:
            intent = book.get("payment_intent", intent_id)
            if intent["status"] != "requires_capture":
                raise Wrong(400, "payment_intent_unexpected_state", f"It is {intent['status']}.")
            return book.cancel(intent)

        return await change(request, work)

    @app.post("/v1/refunds")
    async def refund(request: Request) -> Object:
        def work(fields: dict[str, str]) -> Object:
            intent = book.get("payment_intent", fields["payment_intent"])
            left = intent["amount_received"] - sum(
                one["amount"] for one in _refunds_of(book, intent["id"])
            )
            amount = int(fields.get("amount", left))
            if not 0 < amount <= left:
                raise Wrong(400, "amount_too_large", "More than is left of the charge.")
            # Stripe keeps its fee.
            booked = book.add(
                "txn",
                "balance_transaction",
                amount=-amount,
                fee=0,
                net=-amount,
                currency=intent["currency"],
                exchange_rate=None,
                type="refund",
                source=None,
            )
            given = book.add(
                "re",
                "refund",
                amount=amount,
                currency=intent["currency"],
                payment_intent=intent["id"],
                charge=intent["latest_charge"],
                balance_transaction=booked["id"],
                metadata=_map(fields, "metadata"),
                status="succeeded",
            )
            book.save(booked | {"source": given["id"]})
            book.tell("refund.created", given)
            return given

        return await change(request, work)

    @app.get("/v1/refunds")
    def list_refunds(payment_intent: str) -> Object:
        with book.step():
            return {
                "object": "list",
                "has_more": False,
                "data": _refunds_of(book, payment_intent),
            }

    @app.get("/pay/{page_id}")
    def show(page_id: str, declined: bool = False) -> HTMLResponse:
        with book.step():
            page = book.get("checkout.session", page_id)
        language = page["locale"] if page["locale"] in WORDS else "en"
        words = WORDS[language]
        whole, cents = divmod(page["amount_total"], 100)
        point = "," if language == "de" else "."
        values = words | {
            "language": language,
            "name": page["pretend"]["name"],
            "amount": f"{whole}{point}{cents:02} {page['currency'].upper()}",
            "back_url": page["cancel_url"],
            "message": words["declined"] if declined else "",
            "closed": "" if page["status"] == "open" else "closed",
        }
        shown = PAGE
        for name, value in values.items():
            shown = shown.replace(f"{{{{{name}}}}}", escape(value))
        return HTMLResponse(shown)

    @app.post("/pay/{page_id}")
    async def pay(page_id: str, request: Request) -> RedirectResponse:
        card = dict(parse_qsl((await request.body()).decode())).get("card")

        def work() -> str:
            with book.step():
                page = book.get("checkout.session", page_id)
                if page["status"] == "complete":
                    return str(page["success_url"])
                if card != "works" or page["status"] != "open":
                    return f"/pay/{page_id}?declined={card == 'refused'}"
                _reserve(book, page)
                return str(page["success_url"])

        return RedirectResponse(await asyncio.to_thread(work), 303)

    return app


def _reserve(book: Book, page: Object) -> None:
    amount, asked = page["amount_total"], page["pretend"]
    intent = book.add(
        "pi",
        "payment_intent",
        amount=amount,
        currency=page["currency"],
        status="requires_capture",
        amount_capturable=amount,
        amount_received=0,
        metadata=asked["metadata"],
        capture_method="manual",
    )
    charge = book.add(
        "ch",
        "charge",
        amount=amount,
        amount_captured=0,
        captured=False,
        currency=page["currency"],
        payment_intent=intent["id"],
        balance_transaction=None,
        metadata=asked["metadata"],
    )
    intent["latest_charge"] = charge["id"]
    book.save(intent, "payment_intent.amount_capturable_updated")
    page |= {"status": "complete", "payment_intent": intent["id"]}
    book.save(page, "checkout.session.completed")


def _refunds_of(book: Book, intent_id: str) -> list[Object]:
    return [one for one in book.all("refund") if one["payment_intent"] == intent_id]


def _map(fields: dict[str, str], name: str) -> dict[str, str]:
    """`metadata[payment]=...` as Stripe reads it."""
    return {
        field[len(name) + 1 : -1]: value
        for field, value in fields.items()
        if field.startswith(f"{name}[")
    }
