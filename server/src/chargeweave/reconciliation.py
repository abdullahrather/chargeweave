"""Whether Stripe's own books say the same as the ledger.

The ledger knows what the server had Stripe do. Stripe's list knows what really happened, also what
nobody asked for here: a refund that failed days later, a driver whose bank took the money back,
someone who gave money back on Stripe's website. So each payment is compared by what lies with
Stripe because of it, by both books, whatever led to that.

A difference is shown and never put right by itself, because someone has to know why it is there.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.models import (
    ChargingSession,
    LedgerEntry,
    LedgerTransaction,
    Payment,
    PaymentOrder,
    ProviderEntry,
    ProviderReading,
)
from chargeweave.pricing import Currency
from chargeweave.problems import problems
from chargeweave.stripe import Entry, NotNow, Stripe
from chargeweave.tenancy import InOrganisation

log = logging.getLogger(__name__)

EVERY = timedelta(hours=1)
LOOK_EVERY = timedelta(minutes=1)
# What was booked this shortly before may not be in Stripe's list yet.
FRESH = timedelta(minutes=5)
# So much is read again each time, in case the clocks differ or something came late.
AGAIN = timedelta(hours=1)
# How many differences are shown.
MOST = 100


class Reader:
    """Brings in what Stripe has booked."""

    def __init__(self, sessions: Sessions, stripe: Stripe) -> None:
        self._sessions = sessions
        self._stripe = stripe

    async def run(self) -> None:
        while True:
            try:
                await self.look()
            except (*UNREACHABLE, NotNow) as error:
                log.error("Stripe's list was not read, trying again: %r", error)
            except Exception:  # whatever it was, it must go on
                log.exception("Stripe's list was not read, trying again")
            await asyncio.sleep(LOOK_EVERY.total_seconds())

    async def look(self) -> None:
        now = func.now()
        async with self._sessions.begin() as db:
            # Another server that comes now leaves it alone. If this one stops, the next look does
            # it, and nothing is kept twice.
            mine = await db.execute(
                update(ProviderReading)
                .where(ProviderReading.next_at <= now)
                .values(next_at=now + 5 * LOOK_EVERY)
                .returning(ProviderReading.read_until, now)
            )
            due = mine.one_or_none()
        if due is None:
            return
        read_until, begun = due
        async for page in self._stripe.entries(read_until - AGAIN):
            async with self._sessions.begin() as db:
                for one in page:
                    await _keep(db, one)
        async with self._sessions.begin() as db:
            await db.execute(
                update(ProviderReading).values(
                    read_until=func.greatest(ProviderReading.read_until, begun - FRESH),
                    next_at=begun + EVERY,
                )
            )


async def _keep(db: AsyncSession, one: Entry) -> None:
    keep = func.keep_provider_entry(
        one.id, one.payment_id, one.happened_at, one.kind, one.amount, one.fee
    )
    if not (await db.execute(select(keep))).scalar_one():
        log.error(
            "Stripe has booked %s (%s, %s hundredths) for payment %s, which isn't here",
            *(one.id, one.kind, one.amount, one.payment_id),
        )


class BothBooks(BaseModel):
    currency: Currency
    provider: int = Field(
        description="What lies with Stripe by its own list, in hundredths, less its fees."
    )
    ledger: int = Field(description="The same by the ledger.")


class Difference(BothBooks):
    payment_id: UUID
    created_at: datetime
    site: str = Field(description="As it was called then, like the station.")
    station: str
    session_id: UUID | None = Field(description="Null if it was deleted.")
    last: str | None = Field(
        description="What Stripe booked last for it, such as `charge`, `refund_failure` or "
        "`adjustment`. Null if it has nothing."
    )


class Reconciliation(BaseModel):
    read_until: datetime = Field(
        description="Payments that had something booked after that aren't compared yet, nor are "
        "those that something is still to happen to."
    )
    payments: int = Field(description="How many were compared.")
    sums: list[BothBooks] = Field(description="Of all payments that were compared.")
    differing: int = Field(description="How many payments differ.")
    differences: list[Difference] = Field(description=f"The newest {MOST} of them.")


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Ledger"])


def _compared(organisation_id: UUID, read_until: datetime) -> Any:
    ledger = (
        select(
            PaymentOrder.payment_id,
            func.sum(LedgerEntry.amount).label("amount"),
            func.max(LedgerTransaction.booked_at).label("booked_at"),
        )
        .join(
            LedgerTransaction,
            (LedgerTransaction.organisation_id == organisation_id)
            & (LedgerTransaction.order_id == PaymentOrder.id),
        )
        .join(
            LedgerEntry,
            (LedgerEntry.organisation_id == organisation_id)
            & (LedgerEntry.transaction_id == LedgerTransaction.id)
            & (LedgerEntry.account == "provider"),
        )
        .where(PaymentOrder.organisation_id == organisation_id)
        .group_by(PaymentOrder.payment_id)
        .subquery()
    )
    provider = (
        select(
            ProviderEntry.payment_id,
            func.sum(ProviderEntry.amount - ProviderEntry.fee).label("amount"),
            func.array_agg(
                aggregate_order_by(
                    ProviderEntry.kind, ProviderEntry.happened_at.desc(), ProviderEntry.id
                )
            ).label("kinds"),
        )
        .where(ProviderEntry.organisation_id == organisation_id)
        .group_by(ProviderEntry.payment_id)
        .subquery()
    )
    return (
        select(
            Payment.id.label("payment_id"),
            Payment.created_at,
            Payment.site,
            Payment.station,
            ChargingSession.id.label("session_id"),
            Payment.currency,
            func.coalesce(provider.c.amount, 0).label("provider"),
            func.coalesce(ledger.c.amount, 0).label("ledger"),
            provider.c.kinds[1].label("last"),
        )
        .outerjoin(
            ChargingSession,
            (ChargingSession.organisation_id == organisation_id)
            & (ChargingSession.id == Payment.session_id),
        )
        .outerjoin(ledger, ledger.c.payment_id == Payment.id)
        .outerjoin(provider, provider.c.payment_id == Payment.id)
        .where(
            Payment.organisation_id == organisation_id,
            ledger.c.payment_id.is_not(None) | provider.c.payment_id.is_not(None),
            ledger.c.booked_at.is_(None) | (ledger.c.booked_at < read_until),
            ~exists().where(
                PaymentOrder.organisation_id == organisation_id,
                PaymentOrder.payment_id == Payment.id,
                PaymentOrder.done_at.is_(None),
            ),
        )
        .cte("compared")
    )


@router.get(
    "/payments/reconciliation",
    operation_id="reconcilePayments",
    summary="Whether Stripe's own books say the same as the ledger",
    responses=problems(401, 404, 422),
)
async def reconcile(tenant: InOrganisation) -> Reconciliation:
    async with tenant.may("business.see") as db:
        read_until = (await db.execute(select(ProviderReading.read_until))).scalar_one()
        compared = _compared(tenant.id, read_until)
        differs = compared.c.provider != compared.c.ledger
        sums = await db.execute(
            select(
                compared.c.currency,
                func.sum(compared.c.provider).label("provider"),
                func.sum(compared.c.ledger).label("ledger"),
                func.count().label("payments"),
                func.count().filter(differs).label("differing"),
            )
            .group_by(compared.c.currency)
            .order_by(compared.c.currency)
        )
        found = sums.all()
        differing = sum(row.differing for row in found)
        differences = []
        if differing:
            query = (
                select(compared).where(differs).order_by(compared.c.payment_id.desc()).limit(MOST)
            )
            differences = [
                Difference.model_validate(row, from_attributes=True)
                for row in await db.execute(query)
            ]
    return Reconciliation(
        read_until=read_until,
        payments=sum(row.payments for row in found),
        sums=[BothBooks.model_validate(row, from_attributes=True) for row in found],
        differing=differing,
        differences=differences,
    )
