"""What the owners of sites get, such as a hotel whose car park has the stations.

It is agreed for each site: a part of the revenue without the tax, an amount for each kWh, or
both. Once a month is over, the server writes a statement and books what it owes. A month is what
was booked in it. No booking ever moves to another month, so whatever a station reports late is in
the next statement.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.accounts import Line
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.inventory import find_site
from chargeweave.invoice_pdf import Address, draw_page, write_moment, write_money, write_number
from chargeweave.invoices import PDF
from chargeweave.ledger import after, begin_of, book_settlement, earned
from chargeweave.models import Agreement, InvoiceDetails, Organisation, Statement
from chargeweave.prices import MARKET
from chargeweave.pricing import Currency, round_half_up
from chargeweave.problems import not_found, problems
from chargeweave.tenancy import InOrganisation, enter

log = logging.getLogger(__name__)

EVERY = timedelta(minutes=10)


class AgreementIn(BaseModel):
    name: Annotated[Line, Field(min_length=1)] = Field(description="Who the owner of the site is.")
    address: Address
    percent: Annotated[Decimal, Field(ge=0, le=100, decimal_places=2)] = Field(
        description="Of the revenue without the tax."
    )
    per_kwh: Annotated[Decimal, Field(ge=0, le=100, decimal_places=4)] = Field(
        description="For each kWh, in whole euros or whatever the prices are in."
    )

    @model_validator(mode="after")
    def _something(self) -> AgreementIn:
        if not self.percent and not self.per_kwh:
            raise ValueError("the owner gets nothing")
        return self


class Share(BaseModel):
    """What the owner gets for a month."""

    month: str = Field(description="Such as 2027-01, by the clock in Germany.")
    currency: Currency
    sessions: int = Field(description="Those booked in that month, less those taken back.")
    kwh: float
    revenue: int = Field(description="In hundredths, without the tax.")
    amount: int


class AgreementOut(BaseModel):
    name: str
    address: str
    percent: float
    per_kwh: float
    so_far: list[Share] = Field(description="This month, one for each currency.")


class StatementOut(Share):
    id: UUID
    created_at: datetime
    site: str = Field(description="As it was called then.")
    owner: str


class Content(BaseModel):
    """What a statement says besides its sums."""

    payer: str
    payer_address: str
    name: str
    address: str
    percent: float
    per_kwh: float


def shares(revenue: int, kwh: Decimal, percent: Decimal, per_kwh: Decimal) -> tuple[int, int]:
    """The part of the revenue and the one for the energy, in hundredths."""
    return (
        round_half_up(revenue * Fraction(percent) / 100),
        round_half_up(Fraction(kwh) * Fraction(per_kwh) * 100),
    )


async def _work_out(db: AsyncSession, agreement: Agreement, month: str) -> list[tuple[str, Share]]:
    """With the name of the site."""
    found = []
    for row in await db.execute(earned(agreement.organisation_id, month, month)):
        if row.site_id != agreement.site_id:
            continue
        kwh = row.kwh or Decimal()
        revenue = int(row.total - row.tax)
        share = Share(
            month=month,
            currency=row.currency,
            sessions=row.sessions,
            kwh=float(kwh),
            revenue=revenue,
            amount=sum(shares(revenue, kwh, agreement.percent, agreement.per_kwh)),
        )
        found.append((row.site, share))
    return found


class Settler:
    """Writes the statements of all organisations once a month is over."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def run(self) -> None:
        while True:
            try:
                await self.look()
            except UNREACHABLE as error:
                log.error("months were not settled, trying again: %r", error)
            except Exception:  # whatever it was, the next ones must go on
                log.exception("months were not settled, trying again")
            await asyncio.sleep(EVERY.total_seconds())

    async def look(self) -> None:
        async with self._sessions() as db:
            due = (await db.execute(select("*").select_from(func.settlements_due()))).all()
        for organisation_id, site_id, last_month in due:
            try:
                await self._settle(organisation_id, site_id, last_month)
            except UNREACHABLE:
                raise
            except Exception:  # one site must not stop the others
                log.exception("the site %s was not settled", site_id)

    async def _settle(self, organisation_id: UUID, site_id: UUID, last_month: str) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            # Another server may be at it already.
            agreement = await db.scalar(
                select(Agreement)
                .where(Agreement.site_id == site_id, Agreement.next_month <= last_month)
                .with_for_update(skip_locked=True)
            )
            if agreement is None:
                return
            details = await db.get(InvoiceDetails, organisation_id)
            organisation = await db.get_one(Organisation, organisation_id)
            content = Content(
                payer=details.name if details else organisation.name,
                payer_address=details.address if details else "",
                name=agreement.name,
                address=agreement.address,
                percent=float(agreement.percent),
                per_kwh=float(agreement.per_kwh),
            )
            while agreement.next_month <= last_month:
                for site, share in await _work_out(db, agreement, agreement.next_month):
                    statement = Statement(
                        organisation_id=organisation_id,
                        site_id=site_id,
                        site=site,
                        content=content.model_dump(mode="json"),
                        **share.model_dump(exclude={"kwh"}),
                        kwh=Decimal(str(share.kwh)),
                    )
                    db.add(statement)
                    await db.flush()
                    await book_settlement(db, statement)
                agreement.next_month = after(agreement.next_month)


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Settlements"])


@router.get(
    "/sites/{site_id}/agreement",
    operation_id="getAgreement",
    summary="What the owner of a site gets, and how much that is so far this month",
    description="Null if nothing is agreed.",
    responses=problems(401, 404, 422),
)
async def get_agreement(tenant: InOrganisation, site_id: UUID) -> AgreementOut | None:
    async with tenant.may("business.see") as db:
        await find_site(db, tenant.id, site_id)
        agreement = await _agreement(db, tenant.id, site_id)
        return await _describe(db, agreement) if agreement else None


@router.put(
    "/sites/{site_id}/agreement",
    operation_id="setAgreement",
    summary="Say what the owner of a site gets (owners)",
    description="It counts from the month on that isn't settled yet, for all of that month.",
    responses=problems(401, 403, 404, 422),
)
async def set_agreement(tenant: InOrganisation, site_id: UUID, body: AgreementIn) -> AgreementOut:
    async with tenant.may("billing.manage", alone=True) as db:
        site = await find_site(db, tenant.id, site_id)
        agreement = await _agreement(db, tenant.id, site_id, lock=True)
        if agreement is None:
            agreement = Agreement(
                organisation_id=tenant.id, site_id=site_id, next_month=_this_month()
            )
            db.add(agreement)
        for field, value in body:
            setattr(agreement, field, value)
        if db.is_modified(agreement):
            numbers = {"percent": f"{body.percent:f}", "per_kwh": f"{body.per_kwh:f}"}
            tenant.record(db, "agreement.changed", name=site.name, owner=body.name, **numbers)
        await db.flush()
        return await _describe(db, agreement)


@router.delete(
    "/sites/{site_id}/agreement",
    status_code=204,
    operation_id="deleteAgreement",
    summary="The owner of a site gets nothing any more (owners)",
    description="Months that aren't settled yet are not settled any more.",
    responses=problems(401, 403, 404, 422),
)
async def delete_agreement(tenant: InOrganisation, site_id: UUID) -> None:
    async with tenant.may("billing.manage", alone=True) as db:
        site = await find_site(db, tenant.id, site_id)
        agreement = await _agreement(db, tenant.id, site_id, lock=True)
        if agreement:
            await db.delete(agreement)
            tenant.record(db, "agreement.removed", name=site.name, owner=agreement.name)


@router.get(
    "/statements",
    operation_id="listStatements",
    summary="What owners of sites got, newest first",
    responses=problems(401, 404, 422),
)
async def list_statements(
    tenant: InOrganisation,
    before: Annotated[
        UUID | None, Query(description="The last one of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[StatementOut]:
    query = (
        select(Statement)
        .where(Statement.organisation_id == tenant.id)
        .order_by(Statement.id.desc())
        .limit(limit)
    )
    if before:
        query = query.where(Statement.id < before)
    async with tenant.may("business.see") as db:
        return [
            StatementOut.model_validate(
                {name: getattr(one, name, None) for name in StatementOut.model_fields}
                | {"owner": one.content["name"]}
            )
            for one in await db.scalars(query)
        ]


@router.get(
    "/statements/{statement_id}",
    operation_id="getStatement",
    summary="A statement as a PDF file",
    response_class=Response,
    responses=PDF | problems(401, 404, 422),
)
async def get_statement(
    tenant: InOrganisation, statement_id: UUID, language: Literal["en", "de"] = "en"
) -> Response:
    async with tenant.may("business.see") as db:
        statement = await db.scalar(
            select(Statement).where(
                Statement.organisation_id == tenant.id, Statement.id == statement_id
            )
        )
        if statement is None:
            raise not_found()
    page = _words(statement, language)
    name = _TEXTS[language]["file"].format(month=statement.month)
    return Response(
        await asyncio.to_thread(draw_page, page, statement.created_at),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


def _this_month() -> str:
    return f"{datetime.now(UTC).astimezone(MARKET):%Y-%m}"


async def _agreement(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, *, lock: bool = False
) -> Agreement | None:
    query = select(Agreement).where(
        Agreement.organisation_id == organisation_id, Agreement.site_id == site_id
    )
    agreement: Agreement | None = await db.scalar(query.with_for_update() if lock else query)
    return agreement


async def _describe(db: AsyncSession, agreement: Agreement) -> AgreementOut:
    return AgreementOut(
        name=agreement.name,
        address=agreement.address,
        percent=float(agreement.percent),
        per_kwh=float(agreement.per_kwh),
        so_far=[share for _, share in await _work_out(db, agreement, _this_month())],
    )


_TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Statement",
        "file": "statement-{month}",
        "month": "Month",
        "date": "Date",
        "site": "Site",
        "sessions": "Charging sessions",
        "what": "What for",
        "of": "Of",
        "share": "Share",
        "amount": "Amount",
        "revenue": "Revenue without tax",
        "energy": "Energy",
        "total": "Your share",
        "note": "All amounts are without tax. A month is what was booked in it. Whatever changes "
        "later is in the next statement.",
    },
    "de": {
        "title": "Abrechnung",
        "file": "abrechnung-{month}",
        "month": "Monat",
        "date": "Datum",
        "site": "Standort",
        "sessions": "Ladevorgänge",
        "what": "Wofür",
        "of": "Von",
        "share": "Anteil",
        "amount": "Betrag",
        "revenue": "Umsatz ohne Steuer",
        "energy": "Energie",
        "total": "Ihr Anteil",
        "note": "Alle Beträge sind ohne Steuer. Es zählt, was in dem Monat gebucht wurde. Was "
        "sich später ändert, steht in der nächsten Abrechnung.",
    },
}


def _words(statement: Statement, lang: str) -> dict[str, Any]:
    """For invoice.typ."""
    content = Content.model_validate(statement.content)
    texts = _TEXTS[lang]

    def money(hundredths: int, most: int = 2) -> str:
        return write_money(lang, hundredths / 100, statement.currency, most=most)

    percent, per_kwh = Decimal(str(content.percent)), Decimal(str(content.per_kwh))
    of_revenue, for_energy = shares(statement.revenue, statement.kwh, percent, per_kwh)
    rows = []
    if percent:
        part = write_number(lang, content.percent, 0, most=2)
        rows.append(
            [texts["revenue"], money(statement.revenue), f"{part}\u00a0%", money(of_revenue)]
        )
    if per_kwh:
        kwh = write_number(lang, float(statement.kwh), 3)
        price = write_money(lang, content.per_kwh, statement.currency, most=4)
        rows.append([texts["energy"], f"{kwh}\u00a0kWh", price, money(for_energy)])
    month = begin_of(statement.month)
    return {
        "lang": lang,
        "title": texts["title"],
        "cancels": "",
        "seller": content.payer,
        "seller_address": content.payer_address,
        "seller_tax": "",
        "bill_to": f"{content.name}\n{content.address}",
        "facts": [
            [texts["month"], f"{month:%m/%Y}"],
            [texts["date"], write_moment(lang, statement.created_at).split(",")[0]],
            [texts["site"], statement.site],
            [texts["sessions"], write_number(lang, statement.sessions, 0)],
        ],
        "head": [texts["what"], texts["of"], texts["share"], texts["amount"]],
        "rows": rows,
        "sums": [],
        "total": [texts["total"], money(statement.amount)],
        "notes": [texts["note"]],
    }
