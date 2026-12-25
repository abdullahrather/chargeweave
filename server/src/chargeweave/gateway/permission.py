"""Who may charge: cards the organisation knows, and people who press start on the website.

Drivers of roaming partners are in visitors.py.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import (
    Card,
    ChargingSession,
    Organisation,
    PartnerPermission,
    Payment,
    StationCommand,
)

# After someone pressed start, the driver has this long to plug in.
START_LIFETIME = timedelta(hours=1)


@dataclass(frozen=True)
class Permission:
    verdict: Literal["accepted", "blocked", "expired", "unknown"]
    # Until when a station that remembers the card may rely on it.
    expires_at: datetime | None = None


def judge(card: Card) -> Permission:
    if card.blocked:
        return Permission("blocked")
    if card.expires_at and card.expires_at <= datetime.now(UTC):
        return Permission("expired", card.expires_at)
    return Permission("accepted", card.expires_at)


async def permission(
    db: AsyncSession,
    organisation_id: UUID,
    station_id: UUID,
    number: str,
    *,
    is_contract: bool = False,
) -> Permission | None:
    """Nothing if nobody here knows the card."""
    number = number.upper()
    card = await db.scalar(
        select(Card).where(Card.organisation_id == organisation_id, Card.number == number)
    )
    if card is not None:
        # Anyone could write the number of a contract on a card.
        if card.contract_serial and not is_contract:
            return Permission("unknown")
        return judge(card)
    command = await db.scalar(
        select(StationCommand.id).where(
            StationCommand.station_id == station_id, StationCommand.card_number == number
        )
    )
    if command is None:
        return None
    given = await db.scalar(
        select(PartnerPermission.id).where(PartnerPermission.command_id == command)
    )
    if given:
        # A partner told us to start, and its driver has plugged in.
        await db.execute(
            update(ChargingSession)
            .where(
                ChargingSession.station_id == station_id,
                ChargingSession.card_number == number,
                ChargingSession.ended_at.is_(None),
                ChargingSession.partner_permission_id.is_(None),
            )
            .values(partner_permission_id=given)
        )
    # For a guest only as long as the money is reserved.
    given_up = select(Payment.id).where(
        Payment.organisation_id == organisation_id,
        Payment.command_id == StationCommand.id,
        (Payment.state != "reserved") | Payment.stop_wanted,
    )
    pressed = select(StationCommand.id).where(
        StationCommand.id == command,
        StationCommand.created_at > func.now() - START_LIFETIME,
        ~given_up.exists(),
    )
    return Permission("accepted") if await db.scalar(pressed) else None


async def everybody_may(db: AsyncSession, organisation_id: UUID) -> bool:
    return bool(
        await db.scalar(
            select(Organisation.accept_unknown_cards).where(Organisation.id == organisation_id)
        )
    )
