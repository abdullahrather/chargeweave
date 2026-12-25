"""For drivers without an account: what charging costs here, paying, and what became of it.

A station has a code in the address of its pages, which is what its QR codes say. Whoever has paid
gets a token, and with it sees the session and can stop it.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.accounts import Email
from chargeweave.branding import Brand, brand_of, load_logo
from chargeweave.cashier import PLUG_IN, find_session, is_free
from chargeweave.commands import Evse
from chargeweave.costs import work_out
from chargeweave.database import Database
from chargeweave.emails import invoices as invoices_mail
from chargeweave.inventory import SILENCE, Position, is_online
from chargeweave.invoice_pdf import Address, draw, file_name
from chargeweave.invoices import PDF, InvoiceOut, as_file, invoices_of, logo_on
from chargeweave.mail import File, Mailer
from chargeweave.models import (
    ChargingSession,
    Connector,
    Invoice,
    Payment,
    PriceListVersion,
    SessionCost,
    Site,
    Station,
    sorted_as_read,
)
from chargeweave.price_lists import CostLine, CostOut, prices_now
from chargeweave.pricing import Currency, Prices
from chargeweave.problems import Problem, not_found, problems
from chargeweave.rate_limits import Limit, network, require
from chargeweave.security import hash_token, new_token
from chargeweave.stripe import PaymentError, Stripe
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

# Stripe wants half an hour at least.
PAY_WITHIN = timedelta(minutes=31)
# How many sites one section of the map shows.
MOST_SITES = 300
# A whole car park may come from one address.
PAYING = Limit("guest-payment", 60, timedelta(hours=1))
# So that nobody fills the mailboxes of others.
MAILING = Limit("guest-invoice", 5, timedelta(days=1))

type PointState = Literal["free", "in_use", "out_of_order", "offline"]
type Plug = Literal["type_2", "ccs", "chademo"]
type GuestStep = Literal[
    "paying",  # on Stripe's page, or gone from there
    "expired",  # not paid in time
    "starting",  # paid, and the car can be plugged in
    "charging",
    "stopping",
    "settling",  # over, and the cost is being taken
    "paid",
    "not_charged",  # everything was released
    "failed",  # nothing could be taken, and nobody has to do anything
]


class GuestPoint(BaseModel):
    """A charging point as a guest sees it."""

    organisation: str = Field(description="Who runs it.")
    brand: Brand = Field(description="How that organisation looks.")
    site: str
    address: str
    station: str
    evse: int
    state: PointState
    prices: Prices | None = Field(description="Null if there are none.")
    reserve: int | None = Field(
        description="What has to be reserved on the card, in hundredths. Null if guests can't pay."
    )


class GuestSite(BaseModel):
    """A site on the map, where guests can pay."""

    id: UUID
    name: str
    address: str
    position: Position
    points: int = Field(description="How many cars can charge there at once.")
    free: int = Field(description="How many of the points are free now.")
    kilowatts: float | None = Field(description="Of its fastest point. Null if nobody said so.")
    plugs: list[Plug]


class GuestSites(BaseModel):
    sites: list[GuestSite] = Field(description="Those nearest to the middle first.")
    more: bool = Field(description="Whether there are others in this section of the map.")


class PointInList(BaseModel):
    evse: int
    state: PointState


class GuestStation(BaseModel):
    code: str = Field(description="Of its pages, with which a guest pays.")
    name: str
    kilowatts: float | None = Field(description="Of each point. Null if nobody said so.")
    plug: Plug | None
    prices: Prices
    points: list[PointInList]


class GuestSiteDetails(BaseModel):
    id: UUID
    organisation: str = Field(description="Who runs it.")
    brand: Brand = Field(description="How that organisation looks.")
    name: str
    address: str
    position: Position | None
    reserve: int = Field(description="What has to be reserved on the card, in hundredths.")
    stations: list[GuestStation]


class PayIn(BaseModel):
    language: Literal["en", "de"] = Field(description="For the invoice, too.")
    bill_to: Address | None = Field(
        default=None, description="A name and address for the invoice, if the guest needs that."
    )
    app: bool = Field(
        default=False,
        description="Paid from the app. The website then shows the way back to it.",
    )


class SendTo(BaseModel):
    email: Email


class PhoneIn(BaseModel):
    phone: str | None = Field(
        min_length=1,
        max_length=4096,
        pattern=r"^[\x21-\x7e]*$",
        description="Firebase's name for the app on that phone. Null: tell it nothing.",
    )


class PayOut(BaseModel):
    url: str = Field(description="Where the guest pays.")
    token: str = Field(
        description="Stands for the payment from now on. Whoever has it can stop the car."
    )


class GuestSession(BaseModel):
    started_at: datetime
    ended_at: datetime | None
    kwh: float
    power_w: float | None = Field(description="Null once it is over.")
    soc: float | None = Field(description="How full the car's battery is, in percent.")
    cost: CostOut | None = Field(description="So far, while it goes on. Null without prices.")


class GuestPayment(BaseModel):
    brand: Brand = Field(description="Of who runs the station.")
    step: GuestStep
    site: str
    address: str | None = Field(description="Null if the site is gone.")
    station: str
    evse: int
    code: str | None = Field(description="For the page of the station. Null if it is gone.")
    created_at: datetime
    currency: Currency
    reserved: int = Field(description="In hundredths, like the other amounts.")
    captured: int = Field(description="What was taken.")
    refunded: int = Field(description="What was given back of that.")
    plug_in_until: datetime | None = Field(description="While it is `starting`.")
    session: GuestSession | None
    can_tell_phone: bool = Field(
        description="Whether this server can send messages to the app about this payment."
    )
    invoices: list[InvoiceOut] = Field(description="The oldest first.")


router = APIRouter(prefix="/guests", tags=["Guests"])

Code = Annotated[str, Path(max_length=20)]
Token = Annotated[str, Path(max_length=100)]


Latitude = Annotated[float, Query(ge=-90, le=90)]
Longitude = Annotated[float, Query(ge=-180, le=180)]


@router.get(
    "/sites",
    operation_id="findGuestSites",
    summary="Where guests can pay, in a section of the map",
    responses=problems(422),
)
async def find_guest_sites(
    request: Request,
    sessions: Database,
    south: Latitude,
    west: Longitude,
    north: Latitude,
    east: Longitude,
) -> GuestSites:
    if _stripe(request) is None:
        return GuestSites(sites=[], more=False)
    query = select("*").select_from(
        func.sites_for_guests(south, west, north, east, SILENCE, MOST_SITES + 1)
    )
    async with sessions() as db:
        found = (await db.execute(query)).all()
    sites = [
        GuestSite.model_validate(
            row._asdict() | {"position": {"latitude": row.latitude, "longitude": row.longitude}}
        )
        for row in found[:MOST_SITES]
    ]
    return GuestSites(sites=sites, more=len(found) > MOST_SITES)


@router.get(
    "/sites/{site_id}",
    operation_id="getGuestSite",
    summary="A site where guests can pay, with its stations and prices",
    responses=problems(404, 422),
)
async def get_guest_site(request: Request, sessions: Database, site_id: UUID) -> GuestSiteDetails:
    async with sessions.begin() as db:
        organisation_id = await db.scalar(select(func.find_guest_site(site_id)))
        if organisation_id is None or _stripe(request) is None:
            raise not_found()
        await enter(db, organisation_id)
        site = await db.get_one(Site, site_id)
        stations = await db.scalars(
            select(Station)
            .where(Station.organisation_id == organisation_id, Station.site_id == site_id)
            .order_by(sorted_as_read(Station.name), Station.id)
        )
        described = [await _describe_station(db, site, station) for station in stations]
        payable = [station for station in described if station and station.points]
        if not payable:
            raise not_found()
        brand = await brand_of(db, organisation_id)
    position = None
    if site.latitude is not None and site.longitude is not None:
        position = Position(latitude=site.latitude, longitude=site.longitude)
    return GuestSiteDetails(
        id=site.id,
        organisation=brand.name,
        brand=brand,
        name=site.name,
        address=site.address,
        position=position,
        reserve=(site.guest_reserve or 0) * 100,
        stations=payable,
    )


@router.get(
    "/points/{code}/{evse}",
    operation_id="getGuestPoint",
    summary="A charging point, for those who stand in front of it",
    responses=problems(404, 422),
)
async def get_guest_point(
    request: Request, sessions: Database, code: Code, evse: Evse
) -> GuestPoint:
    async with sessions.begin() as db:
        site, station = await _enter_station(db, code)
        return await _describe_point(db, site, station, evse, _stripe(request) is not None)


@router.post(
    "/points/{code}/{evse}/payments",
    status_code=201,
    operation_id="payAsGuest",
    summary="Have an amount reserved, so that charging can begin",
    responses=problems(404, 409, 422, 429, 503),
)
async def pay_as_guest(
    request: Request, sessions: Database, code: Code, evse: Evse, body: PayIn
) -> PayOut:
    await require(sessions, PAYING, network(request))
    stripe = _stripe(request)
    token, token_hash = new_token()
    until = datetime.now(UTC) + PAY_WITHIN
    async with sessions.begin() as db:
        site, station = await _enter_station(db, code)
        point = await _describe_point(db, site, station, evse, stripe is not None)
        if stripe is None or point.prices is None or point.reserve is None:
            raise Problem(409, "guests_refused", "Guests can't pay here.")
        if point.state != "free":
            raise Problem(409, "point_not_free", "The charging point isn't free.")
        payment = Payment(
            organisation_id=station.organisation_id,
            site_id=site.id,
            site=site.name,
            station_id=station.id,
            station=station.name,
            evse=evse,
            currency=point.prices.currency,
            reserved=point.reserve,
            expires_at=until,
            token_hash=token_hash,
            language=body.language,
            bill_to=body.bill_to,
            # If it never gets further than this.
            look_at=until,
        )
        db.add(payment)
    # Without a transaction, because Stripe may take its time.
    web = f"{request.app.state.web_url.rstrip('/')}/{body.language}"
    came_from = "?app=1" if body.app else ""
    try:
        checkout = await stripe.open(
            payment.id,
            amount=payment.reserved,
            currency=payment.currency,
            name=f"{payment.site}, {payment.station}",
            language=body.language,
            until=until,
            paid_url=f"{web}/guest/{token}{came_from}",
            back_url=f"{web}/charge/{code}/{evse}{came_from}",
        )
    except PaymentError as error:
        log.error("payment %s can't be opened: %s", payment.id, error)
        raise Problem(503, "payments_unreachable", "Paying doesn't work right now.") from error
    async with sessions.begin() as db:
        await enter(db, payment.organisation_id)
        payment = await db.get_one(Payment, payment.id)
        payment.reference = checkout.reference
        payment.look_at = func.now() + timedelta(minutes=1)
    return PayOut(url=checkout.url, token=token)


@router.get(
    "/payments/{token}",
    operation_id="getGuestPayment",
    summary="What became of a payment, and of the car",
    responses=problems(404, 422),
)
async def get_guest_payment(request: Request, sessions: Database, token: Token) -> GuestPayment:
    async with sessions.begin() as db:
        payment = await _enter_payment(db, token)
        return await _describe_payment(db, payment, _can_tell(request, payment))


@router.post(
    "/payments/{token}/stop",
    status_code=202,
    operation_id="stopAsGuest",
    summary="Stop charging, or don't begin at all",
    responses=problems(404, 409, 422),
)
async def stop_as_guest(request: Request, sessions: Database, token: Token) -> GuestPayment:
    async with sessions.begin() as db:
        payment = await _enter_payment(db, token, lock=True)
        if payment.state != "reserved":
            raise Problem(409, "session_over", "There is nothing to stop.")
        if not payment.stop_wanted:
            payment.stop_wanted = True
            # The cashier tells the station, also if it isn't connected right now.
            payment.look_at = func.now()
            await db.flush()
        return await _describe_payment(db, payment, _can_tell(request, payment))


@router.put(
    "/payments/{token}/phone",
    status_code=204,
    operation_id="tellGuestPhone",
    summary="Tell a phone what becomes of the car",
    description="When to hurry, when the car takes nothing any more, and when it is over. The "
    "phone is forgotten after the last message.",
    responses=problems(404, 409, 422),
)
async def tell_guest_phone(
    request: Request, sessions: Database, token: Token, body: PhoneIn
) -> None:
    async with sessions.begin() as db:
        payment = await _enter_payment(db, token, lock=True)
        if body.phone and not _can_tell(request, payment):
            raise Problem(409, "no_messages", "There is nothing to tell a phone here.")
        payment.phone = body.phone


@router.get(
    "/payments/{token}/invoices/{invoice_id}",
    operation_id="getGuestInvoice",
    summary="An invoice as a PDF file",
    response_class=Response,
    responses=PDF | problems(404, 422),
)
async def get_guest_invoice(sessions: Database, token: Token, invoice_id: UUID) -> Response:
    async with sessions.begin() as db:
        payment = await _enter_payment(db, token)
        invoice = await db.scalar(
            select(Invoice).where(Invoice.payment_id == payment.id, Invoice.id == invoice_id)
        )
        if invoice is None:
            raise not_found()
        logo = await logo_on(db, invoice)
    return await as_file(invoice, logo)


@router.post(
    "/payments/{token}/invoices/email",
    status_code=204,
    operation_id="emailGuestInvoices",
    summary="Send the invoices by email",
    description="The address isn't stored.",
    responses=problems(404, 409, 422, 429, 503),
)
async def email_guest_invoices(
    request: Request, sessions: Database, token: Token, body: SendTo
) -> None:
    async with sessions.begin() as db:
        payment = await _enter_payment(db, token)
        query = select(Invoice).where(Invoice.payment_id == payment.id).order_by(Invoice.id)
        invoices = (await db.scalars(query)).all()
        logos = [await logo_on(db, one) for one in invoices]
        brand = await brand_of(db, payment.organisation_id)
        logo = await load_logo(db, payment.organisation_id, brand.logo.id if brand.logo else None)
    if not invoices:
        raise Problem(409, "no_invoice", "There is no invoice yet.")
    await require(sessions, MAILING, str(payment.id))
    mailer: Mailer = request.app.state.mailer
    page = f"{request.app.state.web_url.rstrip('/')}/{payment.language}/guest/{token}"
    drawn = await asyncio.gather(
        *(asyncio.to_thread(draw, one, its) for one, its in zip(invoices, logos, strict=True))
    )
    files = tuple(File(file_name(one), pdf) for one, pdf in zip(invoices, drawn, strict=True))
    seller = invoices[-1].content["seller"]["name"]
    try:
        await mailer.send(
            invoices_mail(
                body.email,
                payment.language,
                seller,
                page,
                files,
                brand,
                logo.image if logo else None,
            )
        )
    except OSError as error:  # smtplib's own errors, too
        log.error("invoices of payment %s were not sent: %r", payment.id, error)
        raise Problem(503, "mail_unreachable", "Sending doesn't work right now.") from error


def _can_tell(request: Request, payment: Payment) -> bool:
    return request.app.state.phones is not None and payment.state in ("open", "reserved")


def _stripe(request: Request) -> Stripe | None:
    stripe: Stripe | None = request.app.state.stripe
    return stripe


async def _enter_station(db: AsyncSession, code: str) -> tuple[Site, Station]:
    found = (await db.execute(select("*").select_from(func.find_guest_station(code)))).first()
    if found is None:
        raise not_found()
    organisation_id, station_id = found
    await enter(db, organisation_id)
    station = await db.get_one(Station, station_id)
    return await db.get_one(Site, station.site_id), station


async def _enter_payment(db: AsyncSession, token: str, *, lock: bool = False) -> Payment:
    query = select("*").select_from(func.find_guest_payment(hash_token(token)))
    found = (await db.execute(query)).first()
    if found is None:
        raise not_found()
    organisation_id, payment_id = found
    await enter(db, organisation_id)
    return await db.get_one(Payment, payment_id, with_for_update=lock)


async def _statuses(db: AsyncSession, station: Station) -> dict[int, set[str]]:
    """What the connectors of each charging point say."""
    found = await db.execute(
        select(Connector.evse, func.array_agg(Connector.status))
        .where(Connector.station_id == station.id)
        .group_by(Connector.evse)
        .order_by(Connector.evse)
    )
    return {evse: set(statuses) for evse, statuses in found}


async def _state_of(
    db: AsyncSession, station: Station, evse: int, statuses: set[str]
) -> PointState:
    if not is_online(station):
        return "offline"
    if statuses <= {"faulted", "unavailable"}:
        return "out_of_order"
    return "free" if await is_free(db, station, evse) else "in_use"


async def _describe_station(db: AsyncSession, site: Site, station: Station) -> GuestStation | None:
    """Nothing if it has no prices, because guests can't pay there."""
    prices = await prices_now(db, site, station)
    if prices is None:
        return None
    points = []
    for evse, statuses in (await _statuses(db, station)).items():
        state = await _state_of(db, station, evse, statuses)
        # Where a car is plugged in already, only its driver can pay.
        if state == "free" and statuses != {"available"}:
            state = "in_use"
        points.append(PointInList(evse=evse, state=state))
    return GuestStation.model_validate(
        {
            "code": station.guest_code,
            "name": station.name,
            "kilowatts": station.kilowatts,
            "plug": station.plug,
            "prices": prices,
            "points": points,
        }
    )


async def _describe_point(
    db: AsyncSession, site: Site, station: Station, evse: int, payments_work: bool
) -> GuestPoint:
    points = await _statuses(db, station)
    if evse not in points:
        raise not_found()
    state = await _state_of(db, station, evse, points[evse])
    prices = await prices_now(db, site, station)
    brand = await brand_of(db, station.organisation_id)
    can_pay = payments_work and prices and site.guest_reserve
    return GuestPoint(
        organisation=brand.name,
        brand=brand,
        site=site.name,
        address=site.address,
        station=station.name,
        evse=evse,
        state=state,
        prices=prices,
        reserve=site.guest_reserve * 100 if can_pay and site.guest_reserve else None,
    )


async def _describe_payment(
    db: AsyncSession, payment: Payment, can_tell_phone: bool
) -> GuestPayment:
    session = await find_session(db, payment)
    goes_on = session is not None and session.ended_at is None and not session.abandoned
    step: GuestStep
    match payment.state:
        case "open":
            step = "paying"
        case "captured":
            step = "paid"
        case "released":
            step = "not_charged"
        case "reserved" if session is None:
            step = "settling" if payment.stop_wanted else "starting"
        case "reserved" if goes_on:
            step = "stopping" if payment.stop_wanted else "charging"
        case "reserved":
            step = "settling"
        case "expired":
            step = "expired"
        case _:
            step = "failed"
    station = await db.get(Station, payment.station_id)
    site = await db.get(Site, payment.site_id)
    until = (payment.reserved_at or payment.created_at) + PLUG_IN
    return GuestPayment.model_validate(
        {
            "brand": await brand_of(db, payment.organisation_id),
            "step": step,
            "site": payment.site,
            "address": site and site.address,
            "station": payment.station,
            "evse": payment.evse,
            "code": station and station.guest_code,
            "created_at": payment.created_at,
            "currency": payment.currency,
            "reserved": payment.reserved,
            "captured": payment.captured,
            "refunded": payment.refunded,
            "plug_in_until": until if step == "starting" else None,
            "session": session and await _describe_session(db, session, goes_on),
            "can_tell_phone": can_tell_phone,
            "invoices": (await invoices_of(db, payment.organisation_id, [payment.id]))[payment.id],
        }
    )


async def _describe_session(
    db: AsyncSession, session: ChargingSession, goes_on: bool
) -> GuestSession:
    wh = (session.meter_wh or 0) - (session.meter_start_wh or 0)
    return GuestSession(
        started_at=session.started_at,
        ended_at=None if goes_on else session.ended_at or session.measured_at,
        kwh=float(max(wh, 0)) / 1000,
        power_w=float(session.power_w) if goes_on and session.power_w is not None else None,
        soc=None if session.soc is None else float(session.soc),
        cost=await _cost_of(db, session),
    )


async def _cost_of(db: AsyncSession, session: ChargingSession) -> CostOut | None:
    """The newest result, or what it costs so far."""
    if session.price_version_id is None:
        return None
    result = await db.scalar(
        select(SessionCost)
        .where(SessionCost.session_id == session.id)
        .order_by(SessionCost.id.desc())
        .limit(1)
    )
    if result:
        return CostOut.model_validate(
            {
                "currency": result.currency,
                "total": result.total,
                "tax": result.tax,
                "lines": [CostLine.model_validate(line) for line in result.lines],
            }
        )
    version = await db.get_one(PriceListVersion, session.price_version_id)
    return await work_out(db, session, Prices.model_validate(version.prices))
