"""Payments of guests: an amount is reserved, what the session costs is taken, the rest let go.

`settle` compares what a session costs with what was paid and writes down what Stripe should do.
The cashier has it done, again and again until Stripe has answered, see cashier.py.

What Stripe tells by itself is only a reason to look. So it does no harm if it comes twice, late,
in the wrong order or not at all.
"""

import json
import logging
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Database
from chargeweave.invoices import InvoiceOut, invoices_of
from chargeweave.models import ChargingSession, Payment, PaymentOrder, SessionCost
from chargeweave.pricing import Currency
from chargeweave.problems import problems
from chargeweave.stripe import is_signed
from chargeweave.tenancy import InOrganisation

log = logging.getLogger(__name__)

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
    if payment is None or await order_of(db, payment):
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
            await order(db, payment, "release", payment.reserved)
        else:
            await order(db, payment, "capture", wanted)
    elif payment.state == "captured":
        too_much = payment.captured - payment.refunded - wanted
        if too_much > 0:
            await order(db, payment, "refund", too_much)


async def order(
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


async def order_of(db: AsyncSession, payment: Payment) -> PaymentOrder | None:
    """What Stripe should do for it right now."""
    order: PaymentOrder | None = await db.scalar(
        select(PaymentOrder).where(
            PaymentOrder.organisation_id == payment.organisation_id,
            PaymentOrder.payment_id == payment.id,
            PaymentOrder.done_at.is_(None),
        )
    )
    return order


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
    invoices: list[InvoiceOut] = Field(description="The oldest first.")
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
    async with tenant.may("business.see") as db:
        found = (await db.execute(query)).all()
        invoices = await invoices_of(db, tenant.id, [payment.id for payment, _ in found])
        return [
            PaymentOut.model_validate(
                {name: getattr(payment, name, None) for name in PaymentOut.model_fields}
                | {"session_id": session, "invoices": invoices.get(payment.id, [])}
            )
            for payment, session in found
        ]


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
