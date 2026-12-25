"""Invoices for guests: one for each payment, over exactly what was taken.

The cashier issues them in the same database transaction that says the money was taken, so there
is never one without the other. If something is given back later, the invoice is cancelled by
another one and a new one is issued. What an invoice says is kept as it was then.

The numbers of an organisation have no gaps: its row with the next number stays locked until the
invoice is saved.
"""

import asyncio
from collections import defaultdict
from collections.abc import Collection
from fractions import Fraction
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from chargeweave.branding import load_logo
from chargeweave.invoice_pdf import Content, ContentLine, InvoiceDetailsIO, draw, file_name
from chargeweave.models import (
    ChargingSession,
    Invoice,
    InvoiceDetails,
    Logo,
    Organisation,
    Payment,
    PriceListVersion,
    SessionCost,
    Site,
)
from chargeweave.pricing import Prices, tax_in
from chargeweave.problems import not_found, problems
from chargeweave.tenancy import InOrganisation


class InvoiceOut(BaseModel):
    id: UUID
    number: str
    cancels: str | None = Field(description="The number of the invoice that it takes back.")


async def keep_invoices(db: AsyncSession, payment: Payment) -> None:
    """Makes the invoices say what was taken by now. Call it with the payment locked."""
    other = aliased(Invoice)
    counts = await db.scalar(
        select(Invoice).where(
            Invoice.organisation_id == payment.organisation_id,
            Invoice.payment_id == payment.id,
            Invoice.cancels.is_(None),
            ~exists().where(
                other.organisation_id == Invoice.organisation_id, other.cancels == Invoice.id
            ),
        )
    )
    paid = payment.captured - payment.refunded
    if paid == (counts.total if counts else 0):
        return
    details = await db.get(InvoiceDetails, payment.organisation_id, with_for_update=True)
    if details is None:
        return  # paid before there were invoices
    if counts:
        await _issue(
            db,
            details,
            payment,
            total=-counts.total,
            tax=-counts.tax,
            content=counts.content | {"cancels": counts.number},
            cancels=counts.id,
        )
    if paid:
        content = await _describe(db, details, payment, paid)
        tax = tax_in(paid, Fraction(str(content.tax_percent)))
        await _issue(
            db, details, payment, total=paid, tax=tax, content=content.model_dump(mode="json")
        )


async def _issue(
    db: AsyncSession, details: InvoiceDetails, payment: Payment, **values: Any
) -> None:
    db.add(
        Invoice(
            organisation_id=payment.organisation_id,
            number=f"{details.prefix}{details.next_number:05}",
            payment_id=payment.id,
            currency=payment.currency,
            **values,
        )
    )
    details.next_number += 1
    await db.flush()


async def _describe(
    db: AsyncSession, details: InvoiceDetails, payment: Payment, paid: int
) -> Content:
    session = await db.get_one(ChargingSession, payment.session_id)
    # The newest result that explains the amount. A later and dearer one is not charged.
    found = await db.execute(
        select(SessionCost, PriceListVersion.prices)
        .join(PriceListVersion, PriceListVersion.id == SessionCost.price_version_id)
        .where(SessionCost.session_id == session.id)
        .order_by(SessionCost.total != paid, SessionCost.total < paid, SessionCost.id.desc())
        .limit(1)
    )
    cost, prices = found.one()
    lines = [ContentLine.model_validate(line) for line in cost.lines]
    if cost.total != paid:
        lines.append(ContentLine(kind="not_charged", amount=paid - cost.total))
    site = await db.get(Site, payment.site_id)
    organisation = await db.get_one(Organisation, payment.organisation_id)
    return Content(
        seller=InvoiceDetailsIO.model_validate(details, from_attributes=True),
        language="de" if payment.language == "de" else "en",
        bill_to=payment.bill_to,
        site=payment.site,
        address=site.address if site else None,
        station=payment.station,
        evse=payment.evse,
        started_at=session.started_at,
        ended_at=session.ended_at or session.measured_at or session.started_at,
        tax_percent=float(Prices.model_validate(prices).tax_percent),
        lines=lines,
        colour=organisation.colour,
        logo=organisation.logo_id,
    )


async def invoices_of(
    db: AsyncSession, organisation_id: UUID, payments: Collection[UUID]
) -> dict[UUID, list[InvoiceOut]]:
    """The oldest first."""
    found: dict[UUID, list[InvoiceOut]] = defaultdict(list)
    rows = await db.scalars(
        select(Invoice)
        .where(Invoice.organisation_id == organisation_id, Invoice.payment_id.in_(payments))
        .order_by(Invoice.id)
    )
    for one in rows:
        cancels = one.content["cancels"]
        found[one.payment_id].append(InvoiceOut(id=one.id, number=one.number, cancels=cancels))
    return found


async def logo_on(db: AsyncSession, invoice: Invoice) -> Logo | None:
    logo_id = invoice.content.get("logo")
    return await load_logo(db, invoice.organisation_id, UUID(logo_id) if logo_id else None)


async def as_file(invoice: Invoice, logo: Logo | None) -> Response:
    return Response(
        await asyncio.to_thread(draw, invoice, logo),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{file_name(invoice)}"',
            "Cache-Control": "private, no-store",
        },
    )


PDF: dict[int | str, dict[str, Any]] = {200: {"content": {"application/pdf": {}}}}

router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Ledger"])


@router.get(
    "/invoice-details",
    operation_id="getInvoiceDetails",
    summary="Who the invoices are from",
    description="Null as long as nobody has said so. Guests can't pay until then.",
    responses=problems(401, 404, 422),
)
async def get_invoice_details(tenant: InOrganisation) -> InvoiceDetailsIO | None:
    async with tenant.may("business.see") as db:
        details = await db.get(InvoiceDetails, tenant.id)
        if details is None:
            return None
        return InvoiceDetailsIO.model_validate(details, from_attributes=True)


@router.put(
    "/invoice-details",
    operation_id="setInvoiceDetails",
    summary="Say who the invoices are from (owners)",
    description="It counts for the next invoices. Those that were issued stay as they are.",
    responses=problems(401, 403, 404, 422),
)
async def set_invoice_details(tenant: InOrganisation, body: InvoiceDetailsIO) -> InvoiceDetailsIO:
    async with tenant.may("billing.manage", alone=True) as db:
        details = await db.get(InvoiceDetails, tenant.id, with_for_update=True)
        if details is None:
            details = InvoiceDetails(organisation_id=tenant.id)
            db.add(details)
        for field, value in body.model_dump().items():
            setattr(details, field, value)
        if db.is_modified(details):
            tenant.record(db, "invoices.changed")
        return body


@router.get(
    "/invoices/{invoice_id}",
    operation_id="getInvoice",
    summary="An invoice as a PDF file",
    response_class=Response,
    responses=PDF | problems(401, 404, 422),
)
async def get_invoice(tenant: InOrganisation, invoice_id: UUID) -> Response:
    async with tenant.may("business.see") as db:
        invoice = await db.scalar(
            select(Invoice).where(Invoice.organisation_id == tenant.id, Invoice.id == invoice_id)
        )
        if invoice is None:
            raise not_found()
        logo = await logo_on(db, invoice)
    return await as_file(invoice, logo)
