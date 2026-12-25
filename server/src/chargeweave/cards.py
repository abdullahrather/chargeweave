"""Cards that may charge at an organisation's stations."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.accounts import Line
from chargeweave.models import Card, Organisation, Vehicle
from chargeweave.organisations import Name
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation
from chargeweave.vehicles import card_moved

# PostgreSQL's name for the notifications: the organisation whose cards have changed.
CHANNEL = "cards"

# What stations send when a card is held to them. OCPP doesn't care about upper and lower case.
# 1.6 takes 20 characters, 2.0.1 36.
CardNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, min_length=1, max_length=36, pattern=r"^[!-~]*$"
    ),
]


class CardChange(BaseModel):
    label: Name = Field(description="Whose it is, or what for.")
    blocked: bool = False
    expires_at: AwareDatetime | None = Field(None, description="Null if it doesn't.")
    vehicle_id: UUID | None = Field(None, description="The vehicle it belongs to, if any.")
    at_partners: bool = Field(
        False,
        description="Whether it may also charge at the stations of roaming partners, who are told "
        "its number for that.",
    )


class CardIn(CardChange):
    number: CardNumber = Field(description="As the station reads it from the card.")


class CardOut(BaseModel):
    id: UUID
    number: str
    label: str
    blocked: bool
    expires_at: datetime | None
    expired: bool
    vehicle_id: UUID | None
    vehicle: str | None = Field(description="The vehicle's name.")
    at_partners: bool
    contract_ends_at: datetime | None = Field(
        description="When the certificate of a car's contract ends. Null for other cards."
    )
    created_at: datetime


router = APIRouter(prefix="/organisations/{organisation_id}/cards", tags=["Cards"])


# A card's number is all it takes to copy it, so not everyone sees them.
@router.get(
    "",
    operation_id="listCards",
    summary="The cards that may charge, newest first (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def list_cards(
    tenant: InOrganisation,
    search: Annotated[Line, Query(description="Part of the label or the number.")] = "",
    at_partners: Annotated[
        bool, Query(description="Only those that may charge at partners' stations right now.")
    ] = False,
    before: Annotated[
        UUID | None, Query(description="The last card of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[CardOut]:
    query = (
        select(Card, Vehicle.name)
        .outerjoin(Vehicle, Vehicle.id == Card.vehicle_id)
        .where(Card.organisation_id == tenant.id)
        .order_by(Card.id.desc())
        .limit(limit)
    )
    if search:
        query = query.where(
            or_(
                Card.label.icontains(search, autoescape=True),
                Card.number.contains(search.upper(), autoescape=True),
            )
        )
    if at_partners:
        expired = Card.expires_at <= func.now()
        query = query.where(Card.at_partners, ~Card.blocked, expired.is_not(True))
    if before:
        query = query.where(Card.id < before)
    async with tenant.may("fleet.manage") as db:
        return [out(card, vehicle) for card, vehicle in await db.execute(query)]


@router.post(
    "",
    status_code=201,
    operation_id="addCard",
    summary="Add a card (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_card(tenant: InOrganisation, body: CardIn) -> CardOut:
    async with tenant.may("fleet.manage") as db:
        vehicle = await vehicle_name(db, tenant.id, body.vehicle_id)
        card = Card(organisation_id=tenant.id, **body.model_dump())
        db.add(card)
        tenant.record(db, "card.added", label=body.label)
        try:
            await db.flush()
        except IntegrityError as error:
            raise Problem(409, "card_known", "A card with this number is there already.") from error
        await tell_stations(db, tenant.id)
        if card.vehicle_id:
            await card_moved(db, card)
        return out(card, vehicle)


@router.put(
    "/{card_id}",
    operation_id="changeCard",
    summary="Change, block or unblock a card (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_card(tenant: InOrganisation, card_id: UUID, body: CardChange) -> CardOut:
    async with tenant.may("fleet.manage") as db:
        card = await find_card(db, tenant.id, card_id)
        if card.contract_serial and body.at_partners:
            raise Problem(409, "contract_stays", "Partners' stations don't know our contracts.")
        vehicle = await vehicle_name(db, tenant.id, body.vehicle_id)
        if card.blocked != body.blocked:
            tenant.record(
                db, "card.blocked" if body.blocked else "card.unblocked", label=body.label
            )
        changed = (body.label, body.expires_at, body.vehicle_id, body.at_partners)
        if (card.label, card.expires_at, card.vehicle_id, card.at_partners) != changed:
            tenant.record(db, "card.changed", before=card.label, after=body.label)
        if (card.blocked, card.expires_at) != (body.blocked, body.expires_at):
            await tell_stations(db, tenant.id)
        card.label, card.blocked, card.expires_at = body.label, body.blocked, body.expires_at
        card.at_partners = body.at_partners
        if card.vehicle_id != body.vehicle_id:
            card.vehicle_id = body.vehicle_id
            await db.flush()
            await card_moved(db, card)
        return out(card, vehicle)


@router.delete(
    "/{card_id}",
    status_code=204,
    operation_id="deleteCard",
    summary="Delete a card, and its label in past sessions (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def delete_card(tenant: InOrganisation, card_id: UUID) -> None:
    async with tenant.may("fleet.manage") as db:
        card = await find_card(db, tenant.id, card_id)
        tenant.record(db, "card.deleted", label=card.label)
        await tell_stations(db, tenant.id)
        await db.delete(card)


async def tell_stations(db: AsyncSession, organisation_id: UUID) -> None:
    """Stations keep the cards too. The gateways send them the change."""
    await db.execute(
        update(Organisation)
        .where(Organisation.id == organisation_id)
        .values(cards_version=Organisation.cards_version + 1)
    )
    await db.execute(select(func.pg_notify(CHANNEL, str(organisation_id))))


async def vehicle_name(
    db: AsyncSession, organisation_id: UUID, vehicle_id: UUID | None
) -> str | None:
    if vehicle_id is None:
        return None
    name = await db.scalar(
        select(Vehicle.name)
        .where(Vehicle.organisation_id == organisation_id, Vehicle.id == vehicle_id)
        # Nobody deletes it until the card has it.
        .with_for_update(read=True, key_share=True)
    )
    if name is None:
        raise not_found()
    return name


def out(card: Card, vehicle: str | None) -> CardOut:
    return CardOut(
        id=card.id,
        number=card.number,
        label=card.label,
        blocked=card.blocked,
        expires_at=card.expires_at,
        expired=card.expires_at is not None and card.expires_at <= datetime.now(UTC),
        vehicle_id=card.vehicle_id,
        vehicle=vehicle,
        at_partners=card.at_partners,
        contract_ends_at=card.contract_ends_at,
        created_at=card.created_at,
    )


async def find_card(db: AsyncSession, organisation_id: UUID, card_id: UUID) -> Card:
    card = await db.scalar(
        select(Card).where(Card.organisation_id == organisation_id, Card.id == card_id)
    )
    if card is None:
        raise not_found()
    return card
