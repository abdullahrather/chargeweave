"""Payments of guests: an amount is reserved, what the session costs is taken, the rest let go.

`settle` compares what a session costs with what was paid and writes down what Stripe should do.
The Cashier has it done, again and again until Stripe has answered, and books it in the same
database transaction that says it is done. Each order happens once at Stripe, see stripe.py.

What Stripe tells by itself is only a reason to look. So it does no harm if it comes twice, late,
in the wrong order or not at all.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import UNREACHABLE, Database, Sessions
from chargeweave.ledger import book_payment
from chargeweave.models import ChargingSession, Payment, PaymentOrder, SessionCost
from chargeweave.pricing import Currency
from chargeweave.problems import problems
from chargeweave.stripe import Known, NotNow, Refused, Stripe, is_signed
from chargeweave.tenancy import InOrganisation, enter

log = logging.getLogger(__name__)

EVERY = 1.0
AT_ONCE = 10
# Longer than anything with Stripe takes. After that another server may try.
LEASE = timedelta(minutes=2)
# How often it looks whether a guest has paid, if Stripe doesn't tell.
LOOK_EVERY = timedelta(minutes=1)
LONGEST_WAIT = 600

# Stripe charges no smaller amounts, in hundredths. What costs less is free for guests.
LEAST: dict[str, int] = {
    "EUR": 50,
    "CHF": 50,
    "CZK": 1500,
    "DKK": 250,
    "GBP": 30,
    "NOK": 300,
    "PLN": 200,
    "SEK": 300,
    "USD": 50,
}

type PaymentState = Literal["open", "expired", "reserved", "released", "captured", "failed"]


async def settle(db: AsyncSession, session_id: UUID) -> None:
    """Orders what is left to do for the payment of a session that is over, if it has one."""
    payment = await db.scalar(
        select(Payment).where(Payment.session_id == session_id).with_for_update()
    )
    if payment is None or await _order_of(db, payment):
        return  # the order that is under way comes back here when it is done
    owed = await db.scalar(
        select(SessionCost.total)
        .where(SessionCost.session_id == session_id)
        .order_by(SessionCost.id.desc())
        .limit(1)
    )
    # Never more than the guest has agreed to.
    wanted = min(owed or 0, payment.reserved)
    if payment.state == "reserved":
        if wanted < LEAST[payment.currency]:
            await _order(db, payment, "release", payment.reserved)
        else:
            await _order(db, payment, "capture", wanted)
    elif payment.state == "captured":
        too_much = payment.captured - payment.refunded - wanted
        if too_much > 0:
            await _order(db, payment, "refund", too_much)


async def _order(
    db: AsyncSession, payment: Payment, kind: Literal["capture", "release", "refund"], amount: int
) -> None:
    db.add(
        PaymentOrder(
            organisation_id=payment.organisation_id,
            payment_id=payment.id,
            kind=kind,
            amount=amount,
        )
    )
    payment.look_at = func.now()
    payment.tries = 0
    await db.flush()


async def _order_of(db: AsyncSession, payment: Payment) -> PaymentOrder | None:
    """What Stripe should do for it right now."""
    order: PaymentOrder | None = await db.scalar(
        select(PaymentOrder).where(
            PaymentOrder.organisation_id == payment.organisation_id,
            PaymentOrder.payment_id == payment.id,
            PaymentOrder.done_at.is_(None),
        )
    )
    return order


class Cashier:
    """Has everything done that is ordered, and finds out who has paid."""

    def __init__(self, sessions: Sessions, stripe: Stripe) -> None:
        self._sessions = sessions
        self._stripe = stripe

    async def run(self) -> None:
        while True:
            try:
                more = await self.look()
            except UNREACHABLE as error:
                log.error("payments were not looked at, trying again: %r", error)
                more = False
            except Exception:  # whatever it was, the next ones must go on
                log.exception("payments were not looked at, trying again")
                more = False
            if not more:
                await asyncio.sleep(EVERY)

    async def look(self) -> bool:
        """Returns whether there may be more to do right now."""
        async with self._sessions() as db:
            query = select("*").select_from(func.payments_due(AT_ONCE))
            due = (await db.execute(query)).all()
        await asyncio.gather(*(self._work_on(*one) for one in due))
        return len(due) == AT_ONCE

    async def _work_on(self, organisation_id: UUID, payment_id: UUID) -> None:
        try:
            await self._do(organisation_id, payment_id)
        except UNREACHABLE as error:
            log.error("payment %s has to wait: %r", payment_id, error)
        except Exception:  # one payment must not stop the others
            log.exception("payment %s has to wait", payment_id)

    async def _do(self, organisation_id: UUID, payment_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            payment = await db.scalar(
                select(Payment)
                .where(Payment.id == payment_id, Payment.look_at <= func.now())
                .with_for_update(skip_locked=True)
            )
            if payment is None:
                return  # another server is at it
            order = await _order_of(db, payment)
            payment.look_at = until = await _later(db, LEASE)
            payment.tries += 1
        known: Known | None = None
        problem = refused = None
        try:
            known = await self._ask(payment, order)
        except NotNow as error:
            problem = str(error)
            log.warning("payment %s: %s", payment_id, problem)
        except Refused as error:
            problem = refused = str(error)
            log.error("payment %s was refused: %s", payment_id, problem)

        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            payment = await db.get_one(Payment, payment_id, with_for_update=True)
            if order:
                order = await db.get_one(PaymentOrder, order.id)
                if order.done_at:
                    return  # it took so long that another server has done it
            elif payment.look_at != until:
                return  # something was ordered or told in the meantime
            payment.problem = problem
            if problem and not refused:
                wait = timedelta(seconds=min(2**payment.tries, LONGEST_WAIT))
                payment.look_at = await _later(db, wait)
                return
            payment.look_at = None
            payment.tries = 0
            if order:
                order.done_at = func.now()
                order.refused = refused
            if refused:
                if order is None or order.kind != "refund":
                    payment.state = "failed"
            elif order:
                await self._finish(db, payment, order, known)
            elif known:
                payment.state = known.state if known.state != "captured" else "reserved"
                if known.state == "open":
                    payment.look_at = await _later(db, LOOK_EVERY)

    async def _ask(self, payment: Payment, order: PaymentOrder | None) -> Known | None:
        """Without an order, it finds out how things are."""
        if payment.reference is None:
            # The server stopped before it knew the page, so no guest has seen it either.
            return Known("expired")
        if order is None:
            return await self._stripe.look(payment.reference)
        if order.kind == "capture":
            return await self._stripe.capture(payment.reference, order.amount, order.id)
        if order.kind == "release":
            await self._stripe.release(payment.reference, order.id)
        else:
            await self._stripe.refund(payment.reference, order.amount, order.id)
        return None

    async def _finish(
        self, db: AsyncSession, payment: Payment, order: PaymentOrder, known: Known | None
    ) -> None:
        if order.kind == "release":
            payment.state = "released"
            return
        fee = 0
        if known:
            # What Stripe says counts, also if someone took another amount on its own website.
            order.amount = payment.captured = known.captured
            payment.fee = fee = known.fee or 0
            payment.state = "captured"
        else:
            payment.refunded += order.amount
        await db.flush()
        await book_payment(db, payment, order, fee)
        if payment.session_id:
            await settle(db, payment.session_id)


async def _later(db: AsyncSession, wait: timedelta) -> datetime:
    """By the database's clock, which decides what is due."""
    found: datetime = (await db.execute(select(func.now() + wait))).scalar_one()
    return found


class PaymentOut(BaseModel):
    id: UUID
    created_at: datetime
    state: PaymentState = Field(
        description="`open`: the guest hasn't paid yet. `failed`: nothing could be taken."
    )
    site: str = Field(description="As it was called then, like the station.")
    station: str
    evse: int
    session_id: UUID | None = Field(description="Null before it begins, or if it was deleted.")
    currency: Currency
    reserved: int = Field(description="In hundredths, like all amounts.")
    captured: int = Field(description="What was taken of it.")
    refunded: int = Field(description="What was given back of that.")
    fee: int = Field(description="What the payment provider kept.")
    problem: str | None = Field(description="What went wrong last, in the provider's words.")


router = APIRouter()


@router.get(
    "/organisations/{organisation_id}/payments",
    operation_id="listPayments",
    summary="What guests have paid, newest first",
    tags=["Ledger"],
    responses=problems(401, 404, 422),
)
async def list_payments(
    tenant: InOrganisation,
    session_id: UUID | None = None,
    before: Annotated[
        UUID | None, Query(description="The last one of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[PaymentOut]:
    query = (
        select(Payment, ChargingSession.id)
        .outerjoin(
            ChargingSession,
            (ChargingSession.organisation_id == tenant.id)
            & (ChargingSession.id == Payment.session_id),
        )
        .where(Payment.organisation_id == tenant.id)
        .order_by(Payment.id.desc())
        .limit(limit)
    )
    if session_id:
        query = query.where(Payment.session_id == session_id)
    if before:
        query = query.where(Payment.id < before)
    async with tenant.as_member() as (db, _):
        found = []
        for payment, session in await db.execute(query):
            out = PaymentOut.model_validate(payment, from_attributes=True)
            found.append(out.model_copy(update={"session_id": session}))
        return found


# Far more than an event has.
MOST_BYTES = 1_000_000


@router.post("/payments/stripe-events", include_in_schema=False)
async def hear_stripe(request: Request, sessions: Database) -> Response:
    """Stripe tells that something has happened to a payment."""
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MOST_BYTES:
            return Response(status_code=413)
    secret: str = request.app.state.stripe_webhook_secret
    if not secret or not is_signed(secret, request.headers.get("Stripe-Signature", ""), body):
        return Response(status_code=400)
    if payment_id := _payment_in(json.loads(body)):
        async with sessions.begin() as db:
            await db.execute(select(func.look_at_payment(payment_id)))
    return Response(status_code=204)


def _payment_in(event: dict[str, Any]) -> UUID | None:
    """The account may be used for other things, too."""
    try:
        return UUID(event["data"]["object"]["metadata"]["payment"])
    except KeyError, TypeError, ValueError:
        return None
