"""The ledger: what drivers owe and have paid, what of it is revenue, and what is tax.

Each result of costs.py is booked in the same database transaction in which it is written down, so
there is never one without the other. If a later result is another amount, the first booking is
taken back with its opposite and the new one is booked. The database refuses everything else.

Money that Stripe took from a card or gave back is booked with the order that made it do so. It
lies with Stripe then, less its fee.

Months are those in which something was booked. So a month that is over never changes.
"""

import csv
import io
from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, case, exists, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from chargeweave.models import (
    ChargingSession,
    LedgerEntry,
    LedgerTransaction,
    Payment,
    PaymentOrder,
    SessionCost,
    Site,
    Station,
)
from chargeweave.prices import MARKET
from chargeweave.pricing import Currency
from chargeweave.problems import problems
from chargeweave.tenancy import InOrganisation

type Account = Literal["drivers", "revenue", "tax", "provider", "fees"]
type Kind = Literal["session", "payment", "refund"]


async def book(db: AsyncSession, session: ChargingSession, cost: SessionCost) -> None:
    """Makes the ledger say what the session costs by now. Call it with the session locked."""
    amounts = {"drivers": cost.total, "revenue": cost.tax - cost.total, "tax": -cost.tax}
    wanted = {account: amount for account, amount in amounts.items() if amount}
    opposite = aliased(LedgerTransaction)
    booked = await db.scalar(
        select(LedgerTransaction).where(
            LedgerTransaction.organisation_id == session.organisation_id,
            LedgerTransaction.session_id == session.id,
            LedgerTransaction.cost_id.is_not(None),
            LedgerTransaction.takes_back.is_(None),
            ~exists().where(
                opposite.organisation_id == session.organisation_id,
                opposite.takes_back == LedgerTransaction.id,
            ),
        )
    )
    if booked:
        entries = await db.execute(
            select(LedgerEntry.account, LedgerEntry.amount).where(
                LedgerEntry.transaction_id == booked.id
            )
        )
        known = {account: amount for account, amount in entries}
        if (booked.currency, known) == (cost.currency, wanted):
            return
        back = LedgerTransaction(
            organisation_id=booked.organisation_id,
            session_id=booked.session_id,
            cost_id=booked.cost_id,
            charged_at=booked.charged_at,
            site_id=booked.site_id,
            site=booked.site,
            station=booked.station,
            currency=booked.currency,
            takes_back=booked.id,
        )
        await _add(db, back, {account: -amount for account, amount in known.items()})
    if wanted:
        where = await db.execute(
            select(Site.id, Site.name, Station.name.label("station"))
            .join(Station, Station.site_id == Site.id)
            .where(Station.id == session.station_id)
        )
        place = where.one()
        new = LedgerTransaction(
            organisation_id=session.organisation_id,
            session_id=session.id,
            cost_id=cost.id,
            charged_at=session.started_at,
            site_id=place.id,
            site=place.name,
            station=place.station,
            currency=cost.currency,
        )
        await _add(db, new, wanted)


async def book_payment(db: AsyncSession, payment: Payment, order: PaymentOrder, fee: int) -> None:
    """Books money that was taken or, below zero, given back. The payment has a session."""
    began = select(ChargingSession.started_at).where(ChargingSession.id == payment.session_id)
    transaction = LedgerTransaction(
        organisation_id=payment.organisation_id,
        session_id=payment.session_id,
        order_id=order.id,
        charged_at=await db.scalar(began) or payment.created_at,
        site_id=payment.site_id,
        site=payment.site,
        station=payment.station,
        currency=payment.currency,
    )
    paid = -order.amount if order.kind == "refund" else order.amount
    amounts = {"drivers": -paid, "provider": paid - fee, "fees": fee}
    booked = {account: amount for account, amount in amounts.items() if amount}
    await _add(db, transaction, booked)


async def _add(
    db: AsyncSession, transaction: LedgerTransaction, amounts: Mapping[str, int]
) -> None:
    db.add(transaction)
    await db.flush()
    db.add_all(
        LedgerEntry(
            organisation_id=transaction.organisation_id,
            transaction_id=transaction.id,
            account=account,
            amount=amount,
        )
        for account, amount in amounts.items()
    )
    await db.flush()


type Month = Annotated[
    str,
    Query(
        pattern=r"^20\d\d-(0[1-9]|1[0-2])$",
        description="In which it was booked, such as 2027-01, by the clock in Germany.",
    ),
]


class LedgerTransactionOut(BaseModel):
    id: UUID
    kind: Kind = Field(description="What a session costs, or money that was paid or given back.")
    booked_at: datetime
    charged_at: datetime = Field(description="When the session began.")
    session_id: UUID | None = Field(description="Null if the session was deleted.")
    site: str = Field(description="As it was called then, like the station.")
    station: str
    currency: Currency
    total: int = Field(
        description="What the driver owes, in hundredths. Below zero if it takes a booking back, "
        "and for what was paid."
    )
    revenue: int = Field(description="What of that is left without the tax. 0 for payments.")
    tax: int
    fee: int = Field(description="What the payment provider kept of what was paid.")
    takes_back: UUID | None = Field(description="The booking that this one is the opposite of.")
    taken_back: bool = Field(description="Whether there is an opposite of this one.")


class Balance(BaseModel):
    """Everything on an account so far. Those of a currency add up to zero."""

    currency: Currency
    account: Account = Field(
        description="`drivers`: what they still owe. `provider`: what lies with Stripe."
    )
    amount: int = Field(description="In hundredths. Above zero is debit, below is credit.")


class Revenue(BaseModel):
    month: str = Field(description="Such as 2027-01, by the clock in Germany.")
    site_id: UUID
    site: str = Field(description="Its name now, or one it had before it was deleted.")
    currency: Currency
    sessions: int = Field(description="Those booked in that month, less those taken back.")
    total: int = Field(description="In hundredths, with the tax.")
    tax: int


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Ledger"])

_MONTH = func.to_char(func.timezone(MARKET.key, LedgerTransaction.booked_at), "YYYY-MM")


def _within(first: str, last: str) -> ColumnElement[bool]:
    """From the start of the first month to the end of the last."""
    begins = datetime(int(first[:4]), int(first[5:]), 1, tzinfo=MARKET)
    year, month = divmod(int(last[:4]) * 12 + int(last[5:]), 12)
    ends = datetime(year, month + 1, 1, tzinfo=MARKET)
    return (LedgerTransaction.booked_at >= begins) & (LedgerTransaction.booked_at < ends)


def _amount(account: Account) -> ColumnElement[int]:
    return func.coalesce(
        func.sum(LedgerEntry.amount).filter(LedgerEntry.account == account), 0
    ).label(account)


def _transactions(organisation_id: UUID) -> Any:
    opposite = aliased(LedgerTransaction)
    amounts = (
        select(_amount("drivers"), _amount("revenue"), _amount("tax"), _amount("fees"))
        .where(
            LedgerEntry.organisation_id == organisation_id,
            LedgerEntry.transaction_id == LedgerTransaction.id,
        )
        .lateral()
    )
    return (
        select(
            LedgerTransaction.id,
            case(
                (LedgerTransaction.cost_id.is_not(None), "session"),
                (amounts.c.drivers < 0, "payment"),
                else_="refund",
            ).label("kind"),
            LedgerTransaction.booked_at,
            LedgerTransaction.charged_at,
            ChargingSession.id.label("session_id"),
            LedgerTransaction.site,
            LedgerTransaction.station,
            LedgerTransaction.currency,
            amounts.c.drivers.label("total"),
            (-amounts.c.revenue).label("revenue"),
            (-amounts.c.tax).label("tax"),
            amounts.c.fees.label("fee"),
            LedgerTransaction.takes_back,
            exists()
            .where(
                opposite.organisation_id == organisation_id,
                opposite.takes_back == LedgerTransaction.id,
            )
            .label("taken_back"),
        )
        .select_from(LedgerTransaction)
        .join(amounts, true())
        .outerjoin(
            ChargingSession,
            (ChargingSession.organisation_id == organisation_id)
            & (ChargingSession.id == LedgerTransaction.session_id),
        )
        .where(LedgerTransaction.organisation_id == organisation_id)
    )


@router.get(
    "/ledger",
    operation_id="listLedger",
    summary="What was booked, newest first",
    responses=problems(401, 404, 422),
)
async def list_ledger(
    tenant: InOrganisation,
    month: Month | None = None,
    site_id: UUID | None = None,
    session_id: UUID | None = None,
    q: Annotated[
        str | None, Query(max_length=100, description="Part of a site's or station's name.")
    ] = None,
    before: Annotated[
        UUID | None, Query(description="The last one of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[LedgerTransactionOut]:
    query = _transactions(tenant.id).order_by(LedgerTransaction.id.desc()).limit(limit)
    if month:
        query = query.where(_within(month, month))
    if site_id:
        query = query.where(LedgerTransaction.site_id == site_id)
    if session_id:
        query = query.where(LedgerTransaction.session_id == session_id)
    if q and q.strip():
        query = query.where(
            LedgerTransaction.site.icontains(q.strip(), autoescape=True)
            | LedgerTransaction.station.icontains(q.strip(), autoescape=True)
        )
    if before:
        query = query.where(LedgerTransaction.id < before)
    async with tenant.as_member() as (db, _):
        return [
            LedgerTransactionOut.model_validate(row, from_attributes=True)
            for row in await db.execute(query)
        ]


@router.get(
    "/ledger/balances",
    operation_id="listBalances",
    summary="What is on each account by now",
    responses=problems(401, 404, 422),
)
async def list_balances(tenant: InOrganisation) -> list[Balance]:
    query = (
        select(
            LedgerTransaction.currency,
            LedgerEntry.account,
            func.sum(LedgerEntry.amount).label("amount"),
        )
        .join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.transaction_id)
        .where(
            LedgerEntry.organisation_id == tenant.id,
            LedgerTransaction.organisation_id == tenant.id,
        )
        .group_by(LedgerTransaction.currency, LedgerEntry.account)
        .order_by(LedgerTransaction.currency, LedgerEntry.account)
    )
    async with tenant.as_member() as (db, _):
        return [
            Balance.model_validate(row, from_attributes=True) for row in await db.execute(query)
        ]


@router.get(
    "/ledger/export",
    operation_id="exportLedger",
    summary="What was booked in a month, as a table for other programs",
    description="CSV in UTF-8, the oldest first. Amounts have a point and two decimals.",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}} | problems(401, 404, 422),
)
async def export_ledger(tenant: InOrganisation, month: Month) -> Response:
    query = _transactions(tenant.id).where(_within(month, month)).order_by(LedgerTransaction.id)
    table = io.StringIO()
    rows = csv.writer(table)
    names = ("id", "kind", "booked_at", "charged_at", "session_id", "site", "station", "currency")
    rows.writerow([*names, "total", "revenue", "tax", "fee", "takes_back"])
    async with tenant.as_member() as (db, _):
        for row in await db.execute(query):
            rows.writerow(
                [
                    row.id,
                    row.kind,
                    row.booked_at.isoformat(timespec="seconds"),
                    row.charged_at.isoformat(timespec="seconds"),
                    row.session_id,
                    _harmless(row.site),
                    _harmless(row.station),
                    row.currency,
                    *(_decimal(amount) for amount in (row.total, row.revenue, row.tax, row.fee)),
                    row.takes_back,
                ]
            )
    return Response(
        table.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ledger-{month}.csv"'},
    )


def _harmless(name: str) -> str:
    """Spreadsheets would work out a name that begins like a formula."""
    return f"'{name}" if name.startswith(("=", "+", "-", "@", "\t", "\r")) else name


def _decimal(hundredths: int) -> str:
    whole, rest = divmod(abs(int(hundredths)), 100)
    return f"{'-' if hundredths < 0 else ''}{whole}.{rest:02}"


@router.get(
    "/revenue",
    operation_id="listRevenue",
    summary="What each site earned in each month of a year",
    responses=problems(401, 404, 422),
)
async def list_revenue(
    tenant: InOrganisation, year: Annotated[int, Query(ge=2000, le=2099)]
) -> list[Revenue]:
    # One row for each booking, so that a session with tax counts once.
    amounts = _transactions(tenant.id).where(
        _within(f"{year}-01", f"{year}-12"), LedgerTransaction.cost_id.is_not(None)
    )
    booked = amounts.add_columns(
        _MONTH.label("month"), LedgerTransaction.site_id.label("site_id")
    ).subquery()
    query = (
        select(
            booked.c.month,
            booked.c.site_id,
            func.max(booked.c.site).label("site"),
            booked.c.currency,
            func.sum(case((booked.c.takes_back.is_(None), 1), else_=-1)).label("sessions"),
            func.sum(booked.c.total).label("total"),
            func.sum(booked.c.tax).label("tax"),
        )
        .group_by(booked.c.month, booked.c.site_id, booked.c.currency)
        .order_by(booked.c.month, func.sum(booked.c.total).desc(), booked.c.site_id)
    )
    async with tenant.as_member() as (db, _):
        found = [
            Revenue.model_validate(row, from_attributes=True) for row in await db.execute(query)
        ]
        # A site may have got another name in the meantime.
        sites = await db.execute(
            select(Site.id, Site.name).where(Site.organisation_id == tenant.id)
        )
        names = {site_id: name for site_id, name in sites}
        for one in found:
            one.site = names.get(one.site_id, one.site)
        return found
