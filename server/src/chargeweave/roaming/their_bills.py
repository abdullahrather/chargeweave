"""Bills from partners for what our drivers charged at their stations.

A bill is saved as it came and never changed. What looks wrong with it is written next to it, for
people to take up with the partner: a bill is refused only if it can't be read.
"""

import logging
from collections.abc import Iterable
from decimal import Decimal
from fractions import Fraction
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request, Response
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.models import Card, Partner, PartnerBill, PartnerObject, RoamingObject
from chargeweave.roaming import shown
from chargeweave.roaming.handshake import VERSION
from chargeweave.roaming.ocpi import OcpiError, Route, answer, check, read_json
from chargeweave.roaming.pull import UNKNOWN_OBJECT
from chargeweave.roaming.pull import Partner as Connected
from chargeweave.roaming.reckoning import CannotTell, reckon
from chargeweave.roaming.theirs import Bill, Location, Tariff
from chargeweave.roaming.tokens import parties_of
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

# In kWh. Each period of a bill is rounded.
ENERGY_SLACK = Decimal("0.01")

router = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)

BILLS = f"/{VERSION}/yours/cdrs"


@router.post(BILLS)
async def take_bill(request: Request, asking: Connected) -> Response:
    bill = check(Bill, await read_json(request))
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        if (bill.country_code, bill.party_id) not in await parties_of(db, asking.partner_id):
            raise OcpiError(200, 2001, "You didn't say that you speak for this party.")
        id_ = await _save(db, asking.organisation_id, asking.partner_id, bill)
    if id_ is None:
        raise OcpiError(200, 2001, "There is another bill with this id, and none can change.")
    path = BILLS.removeprefix(router.prefix)
    return answer(headers={"Location": f"{asking.roaming.url}{path}/{id_}"})


@router.get(f"{BILLS}/{{id}}")
async def get_bill(request: Request, asking: Connected, id: str) -> Response:
    try:
        wanted = UUID(id)
    except ValueError:
        raise UNKNOWN_OBJECT from None
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.scalar(
            select(PartnerBill).where(
                PartnerBill.id == wanted, PartnerBill.partner_id == asking.partner_id
            )
        )
    if found is None:
        raise UNKNOWN_OBJECT
    return answer(found.body)


async def save(
    db: AsyncSession, organisation_id: UUID, partner_id: UUID, bills: Iterable[Bill]
) -> None:
    for bill in bills:
        if await _save(db, organisation_id, partner_id, bill) is None:
            log.warning("partner %s has changed its bill %s", partner_id, bill.id)


async def _save(
    db: AsyncSession, organisation_id: UUID, partner_id: UUID, bill: Bill
) -> UUID | None:
    """Its id with us, also if we had it. Nothing if we had another one with the same number."""
    body = bill.model_dump(mode="json", exclude_none=True)
    known = await _known(db, bill)
    if known is None:
        partner = await db.get_one(Partner, partner_id)
        card = await _card(db, organisation_id, bill)
        problems, expected, unchecked = await _look_at(db, organisation_id, partner_id, bill)
        cost = bill.total_cost
        saved: UUID | None = await db.scalar(
            insert(PartnerBill)
            .values(
                id=uuid7(),
                organisation_id=organisation_id,
                partner_id=partner_id,
                partner=partner.name,
                country_code=bill.country_code,
                party_id=bill.party_id,
                number=bill.id.lower(),
                session_id=bill.session_id.lower() if bill.session_id else None,
                credits=_credits(bill),
                began_at=bill.start_date_time,
                ended_at=bill.end_date_time,
                card_id=card.id if card else None,
                vehicle_id=card.vehicle_id if card else None,
                kwh=bill.total_energy,
                currency=bill.currency,
                net=cost.excl_vat,
                gross=cost.incl_vat,
                problems=problems,
                expected_net=expected,
                unchecked=unchecked,
                body=body,
            )
            .on_conflict_do_nothing()
            .returning(PartnerBill.id)
        )
        if saved:
            return saved
        # It came twice at the same time.
        known = await _known(db, bill)
        assert known  # noqa: S101  # else it would have been saved
    same = {**known.body, "last_updated": None} == {**body, "last_updated": None}
    return known.id if same else None


def _credits(bill: Bill) -> str | None:
    """The bill that it takes back. The field alone would be one that isn't meant like that."""
    if not bill.credit:
        return None
    # OCPI wants it there, but says nothing about those that don't have it.
    return (bill.credit_reference_id or "").lower()


async def _known(db: AsyncSession, bill: Bill, number: str | None = None) -> PartnerBill | None:
    found: PartnerBill | None = await db.scalar(
        select(PartnerBill).where(
            PartnerBill.country_code == bill.country_code,
            PartnerBill.party_id == bill.party_id,
            PartnerBill.number == (bill.id if number is None else number).lower(),
        )
    )
    return found


async def _card(db: AsyncSession, organisation_id: UUID, bill: Bill) -> Card | None:
    found: Card | None = await db.scalar(
        select(Card).where(
            Card.organisation_id == organisation_id, Card.number == bill.cdr_token.uid.upper()
        )
    )
    return found


async def _look_at(
    db: AsyncSession, organisation_id: UUID, partner_id: UUID, bill: Bill
) -> tuple[list[str], Decimal | None, str | None]:
    """What is wrong, what it should cost without tax, and why that isn't known."""
    problems = []
    uid = bill.cdr_token.uid.upper()
    ours = (organisation_id, "token", shown.card_id(organisation_id, uid))
    # Also one that isn't allowed there any more, or was deleted: the bill can be from before.
    if bill.cdr_token.type != "RFID" or await db.get(RoamingObject, ours) is None:
        problems.append("card")
    if bill.end_date_time < bill.start_date_time:
        problems.append("time")
    if bill.credit:
        before = await _known(db, bill, _credits(bill))
        if before is None or before.credits is not None:
            return [*problems, "takes_back_nothing"], None, None
        if before.net != -bill.total_cost.excl_vat or before.currency != bill.currency:
            problems.append("total")
        return problems, -before.net, None

    energy = sum(
        one.volume
        for period in bill.charging_periods
        for one in period.dimensions
        if one.type == "ENERGY"
    )
    if abs(energy - bill.total_energy) > ENERGY_SLACK:
        problems.append("energy")
    if await _has_other_prices(db, organisation_id, partner_id, bill):
        problems.append("prices")
    zone = await _zone(db, organisation_id, partner_id, bill)
    try:
        expected = reckon(bill, zone)
    except CannotTell as reason:
        return problems, None, reason.why
    cost = bill.total_cost
    if abs(Fraction(cost.excl_vat) - expected.net) > expected.slack or (
        cost.incl_vat is not None and abs(Fraction(cost.incl_vat) - expected.gross) > expected.slack
    ):
        problems.append("total")
    return problems, _decimal(expected.net), None


def _decimal(exact: Fraction) -> Decimal:
    return round(Decimal(exact.numerator) / exact.denominator, 4)


async def _has_other_prices(
    db: AsyncSession, organisation_id: UUID, partner_id: UUID, bill: Bill
) -> bool:
    """Than the partner had told us before the driver came."""
    for tariff in bill.tariffs:
        key = (tariff.country_code, tariff.party_id, tariff.id.lower())
        told = await db.get(PartnerObject, (organisation_id, partner_id, "tariff", *key))
        if told and told.changed_at <= bill.start_date_time:
            before = Tariff.model_validate(told.body)
            if _prices(before) != _prices(tariff):
                return True
    return False


def _prices(tariff: Tariff) -> tuple[Any, ...]:
    return (tariff.currency, tariff.elements, tariff.min_price, tariff.max_price)


async def _zone(
    db: AsyncSession, organisation_id: UUID, partner_id: UUID, bill: Bill
) -> ZoneInfo | None:
    """The bill doesn't say it."""
    key = (bill.country_code, bill.party_id, bill.cdr_location.id.lower())
    place = await db.get(PartnerObject, (organisation_id, partner_id, "location", *key))
    return ZoneInfo(Location.model_validate(place.body).time_zone) if place else None
