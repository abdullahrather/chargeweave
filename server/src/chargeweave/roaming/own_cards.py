"""Partners fetch those of our cards that may charge with them, and ask about one that is held to
one of their stations."""

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.models import Card, Organisation, RoamingObject
from chargeweave.models import Partner as PartnerRow
from chargeweave.roaming import shown
from chargeweave.roaming.handshake import VERSION
from chargeweave.roaming.ocpi import Route, answer, check, read_json
from chargeweave.roaming.pull import Partner, answer_page, find, page_of, shown_to
from chargeweave.roaming.shared import IS_VALID, card_of
from chargeweave.roaming.tokens import UNKNOWN_TOKEN
from chargeweave.tenancy import enter

router = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)


class LocationReferences(BaseModel):
    location_id: Annotated[str, StringConstraints(max_length=36)]
    evse_uids: list[Annotated[str, StringConstraints(max_length=36)]] = []


@router.get(f"/{VERSION}/tokens")
async def list_cards(request: Request, asking: Partner) -> Response:
    page = page_of(request)
    async with shown_to(request, asking) as (db, ours):
        partner = await db.get_one(PartnerRow, asking.partner_id)
        # Who has no stations doesn't need the numbers.
        if all(role["role"] != "CPO" for role in partner.roles):
            return answer_page(request, asking, [], 0, page)
        found, total = await find(db, asking, "token", RoamingObject.updated_at, page)
        cards = [card_of(one, ours) for one, _ in found]
    return answer_page(request, asking, cards, total, page)


# A number may have a slash in it.
@router.post(f"/{VERSION}/tokens/{{uid:path}}/authorize")
async def may_charge(request: Request, asking: Partner, uid: str) -> Response:
    asked = await _where(request)
    if request.query_params.get("type", "RFID").upper() != "RFID":
        raise UNKNOWN_TOKEN
    number = uid.upper()
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = (
            await db.execute(
                select(Card, IS_VALID).where(
                    Card.organisation_id == asking.organisation_id,
                    Card.number == number,
                    Card.at_partners,
                )
            )
        ).one_or_none()
        if found is None:
            raise UNKNOWN_TOKEN
        card, valid = found
        token = await token_of(db, asking.organisation_id, card, valid=valid)
    if not valid:
        return answer({"allowed": "BLOCKED" if card.blocked else "EXPIRED", "token": token})
    allowed: dict[str, Any] = {"allowed": "ALLOWED", "token": token}
    if asked:
        allowed["location"] = asked.model_dump()
    return answer(allowed)


async def token_of(
    db: AsyncSession, organisation_id: UUID, card: Card, *, valid: bool
) -> dict[str, Any]:
    """As it is now. Partners may be told of a change only in a moment."""
    own = await db.get_one(Organisation, organisation_id)
    party = (own.roaming_country, own.roaming_party)
    body = shown.card(organisation_id, party, own.name, card.number, valid=valid)
    id_ = shown.card_id(organisation_id, card.number)
    known = await db.get(RoamingObject, (organisation_id, "token", id_))
    same = known is not None and not known.removed and known.body == body
    return {
        "country_code": own.roaming_country,
        "party_id": own.roaming_party,
        **body,
        "last_updated": shown.moment(known.updated_at if known and same else datetime.now(UTC)),
    }


async def _where(request: Request) -> LocationReferences | None:
    """Partners needn't say it."""
    body = await read_json(request, optional=True)
    return check(LocationReferences, body) if body is not None else None
