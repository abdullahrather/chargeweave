"""Reserving money on a card, taking it and giving it back, with Stripe.

Everything here may be called again after a crash, however much later: it first looks at what has
already happened. Stripe itself forgets its idempotency keys after a day, so they only help
against two calls at the same moment.

The guest types the card number on Stripe's page. It never comes near this server.
"""

import asyncio
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal
from urllib.parse import urlencode
from uuid import UUID

VERSION = "2026-12-16.endive"
TIMEOUT = 20
# Far more than an answer has.
MOST_BYTES = 5_000_000
# How old a signed message may be, in seconds. Stripe's own libraries allow the same.
TOLERANCE = 300

type State = Literal["open", "expired", "reserved", "released", "captured"]
# Takes method, path, form fields and idempotency key. Gives status and body.
type Send = Callable[[str, str, Mapping[str, str], str | None], tuple[int, bytes]]


class PaymentError(Exception):
    pass


class NotNow(PaymentError):
    """Nobody knows whether it has happened. Asking again is safe."""


class Refused(PaymentError):
    """It won't happen, however often it is asked for."""


@dataclass(frozen=True)
class Checkout:
    reference: str
    url: str


@dataclass(frozen=True)
class Known:
    """What Stripe says about a payment. Amounts are in hundredths."""

    state: State
    intent: str | None = None
    captured: int = 0
    # Null as long as Stripe hasn't worked it out.
    fee: int | None = None


@dataclass(frozen=True)
class Entry:
    """A line of Stripe's own books that belongs to a payment. Amounts are in hundredths of the
    payment's currency, below zero if they left the account."""

    id: str
    payment_id: UUID
    happened_at: datetime
    kind: str
    amount: int
    fee: int


def over_http(url: str, key: str) -> Send:
    def send(
        method: str, path: str, fields: Mapping[str, str], once: str | None
    ) -> tuple[int, bytes]:
        encoded = urlencode(fields)
        address = f"{url}{path}?{encoded}" if method == "GET" and encoded else f"{url}{path}"
        request = urllib.request.Request(  # noqa: S310  # always the address from the settings
            address,
            method=method,
            data=None if method == "GET" else encoded.encode(),
            headers={"Authorization": f"Bearer {key}", "Stripe-Version": VERSION}
            | ({"Idempotency-Key": once} if once else {}),
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:  # noqa: S310
                return answer.status, answer.read(MOST_BYTES)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.read(MOST_BYTES)

    return send


class Stripe:
    def __init__(self, send: Send) -> None:
        self._send = send

    async def open(
        self,
        payment_id: UUID,
        *,
        amount: int,
        currency: str,
        name: str,
        language: str,
        until: datetime,
        paid_url: str,
        back_url: str,
    ) -> Checkout:
        """Makes the page on which the guest lets the amount be reserved."""
        page = await self._ask(
            "POST",
            "/v1/checkout/sessions",
            {
                "mode": "payment",
                "client_reference_id": str(payment_id),
                "metadata[payment]": str(payment_id),
                "payment_intent_data[capture_method]": "manual",
                "payment_intent_data[metadata][payment]": str(payment_id),
                # Others can't be reserved and then charged with less.
                "allowed_payment_method_types[0]": "card",
                "line_items[0][quantity]": "1",
                "line_items[0][price_data][currency]": currency.lower(),
                "line_items[0][price_data][unit_amount]": str(amount),
                "line_items[0][price_data][product_data][name]": name,
                "locale": language,
                "expires_at": str(int(until.timestamp())),
                "success_url": paid_url,
                "cancel_url": back_url,
            },
            once=f"open-{payment_id}",
        )
        return Checkout(page["id"], page["url"])

    async def look(self, reference: str) -> Known:
        page = await self._ask(
            "GET",
            f"/v1/checkout/sessions/{reference}",
            {"expand[0]": "payment_intent.latest_charge.balance_transaction"},
        )
        intent = page["payment_intent"]
        if page["status"] != "complete" or intent is None:
            return Known("expired" if page["status"] == "expired" else "open")
        match intent["status"]:
            case "requires_capture":
                return Known("reserved", intent["id"])
            case "canceled":
                return Known("released", intent["id"])
            case "succeeded":
                return Known("captured", intent["id"], intent["amount_received"], _fee(intent))
            case _:
                return Known("open", intent["id"])

    async def capture(self, reference: str, amount: int, order_id: UUID) -> Known:
        """Takes the amount and lets go of the rest. Says what was taken in the end."""
        known = await self.look(reference)
        if known.state == "reserved":
            await self._ask(
                "POST",
                f"/v1/payment_intents/{known.intent}/capture",
                {"amount_to_capture": str(amount)},
                once=f"capture-{order_id}",
            )
            known = await self.look(reference)
        if known.state != "captured":
            raise Refused(f"nothing is reserved any more: {known.state}")
        if known.fee is None:
            raise NotNow("Stripe hasn't worked out its fee yet")
        return known

    async def release(self, reference: str, order_id: UUID) -> None:
        known = await self.look(reference)
        if known.state == "captured":
            raise Refused("it was taken already")
        if known.state == "open":
            path = f"/v1/checkout/sessions/{reference}/expire"
        elif known.state == "reserved":
            path = f"/v1/payment_intents/{known.intent}/cancel"
        else:
            return
        await self._ask("POST", path, {}, once=f"release-{order_id}")

    async def refund(self, reference: str, amount: int, order_id: UUID, payment_id: UUID) -> None:
        known = await self.look(reference)
        if known.state != "captured" or known.intent is None:
            raise Refused("nothing was taken")
        given = await self._ask(
            "GET", "/v1/refunds", {"payment_intent": known.intent, "limit": "100"}
        )
        found = next(
            (one for one in given["data"] if one["metadata"].get("order") == str(order_id)), None
        )
        found = found or await self._ask(
            "POST",
            "/v1/refunds",
            {
                "payment_intent": known.intent,
                "amount": str(amount),
                "metadata[order]": str(order_id),
                "metadata[payment]": str(payment_id),
            },
            once=f"refund-{order_id}",
        )
        if found["status"] in ("failed", "canceled"):
            raise Refused(f"the refund was {found['status']}")

    async def entries(self, since: datetime) -> AsyncIterator[list[Entry]]:
        """What Stripe has booked since then, page by page, the newest first.

        What isn't of a guest's payment is left out: the account may be used for other things, too.
        """
        asked = {"created[gte]": str(int(since.timestamp())), "limit": "100"}
        more: dict[str, str] = {}
        while True:
            page = await self._ask(
                "GET", "/v1/balance_transactions", asked | {"expand[0]": "data.source"} | more
            )
            found = []
            for booked in page["data"]:
                source = booked["source"]
                if isinstance(source, dict) and (payment_id := await self._payment_of(source)):
                    entry = Entry(
                        id=booked["id"],
                        payment_id=payment_id,
                        happened_at=datetime.fromtimestamp(booked["created"], UTC),
                        kind=booked["type"],
                        amount=_amount(booked, source),
                        fee=_in_payments_currency(booked, booked["fee"], source["currency"]),
                    )
                    found.append(entry)
            yield found
            if not page["has_more"]:
                return
            more = {"starting_after": page["data"][-1]["id"]}

    async def _payment_of(self, source: Mapping[str, Any]) -> UUID | None:
        """Disputes and refunds made on Stripe's website only name what they are about."""
        about = source.get("metadata") or {}
        if "payment" not in about and (intent := source.get("payment_intent")):
            about = (await self._ask("GET", f"/v1/payment_intents/{intent}", {}))["metadata"]
        try:
            return UUID(about["payment"])
        except KeyError, ValueError:
            return None

    async def _ask(
        self, method: str, path: str, fields: Mapping[str, str], once: str | None = None
    ) -> Any:
        try:
            status, body = await asyncio.to_thread(self._send, method, path, fields, once)
        except OSError as error:
            raise NotNow(f"no answer: {error!r}") from error
        try:
            answer = json.loads(body)
        except ValueError as error:
            raise NotNow(f"{status} without JSON") from error
        if status < 300:
            return answer
        wrong = answer.get("error", {})
        said = f"{status} {wrong.get('code') or wrong.get('type')}: {wrong.get('message')}"
        # A wrong key or a missing right is ours to put right, and then it goes on.
        if status in (401, 403, 409, 429) or status >= 500:
            raise NotNow(said)
        raise Refused(said)


def _fee(intent: Mapping[str, Any]) -> int | None:
    booked = (intent["latest_charge"] or {}).get("balance_transaction")
    if booked is None:
        return None
    return _in_payments_currency(booked, booked["fee"], intent["currency"])


def _amount(booked: Mapping[str, Any], source: Mapping[str, Any]) -> int:
    if booked["currency"] == source["currency"]:
        return int(booked["amount"])
    # What the source says isn't rounded.
    amount = int(source.get("amount_captured") or source["amount"])
    return amount if booked["amount"] > 0 else -amount


def _in_payments_currency(booked: Mapping[str, Any], amount: int, currency: str) -> int:
    """The account may be in another currency than the price."""
    if booked["currency"] == currency or not amount:
        return amount
    exact = Decimal(amount) / Decimal(str(booked["exchange_rate"]))
    return int(exact.quantize(Decimal(1), ROUND_HALF_UP))


def sign(secret: str, body: bytes, at: int) -> str:
    """What Stripe writes into `Stripe-Signature`."""
    signature = hmac.new(secret.encode(), f"{at}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={at},v1={signature}"


def is_signed(secret: str, header: str, body: bytes, now: float | None = None) -> bool:
    parts = [part.partition("=")[::2] for part in header.split(",")]
    at = next((value for name, value in parts if name == "t"), "")
    if not (at.isascii() and at.isdigit() and len(at) < 15):
        return False
    if abs((time.time() if now is None else now) - int(at)) > TOLERANCE:
        return False
    right = sign(secret, body, int(at)).partition("v1=")[2]
    return any(
        name == "v1" and hmac.compare_digest(value.encode(), right.encode())
        for name, value in parts
    )
