"""We have a partner start and stop charging for one of our cards.

The partner answers twice: at once whether it passes the command on, and later what its station
said. The second answer comes to an address of ours.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid7

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.models import Card, Organisation, Partner, PartnerObject, PartnerOrder
from chargeweave.problems import Problem, not_found, problems
from chargeweave.roaming.handshake import VERSION, Country, Party, endpoint_of, route
from chargeweave.roaming.ocpi import OcpiError, Route, answer, check, read_json
from chargeweave.roaming.outside import PATIENCE, PartnerError, Refused
from chargeweave.roaming.own_cards import token_of
from chargeweave.roaming.partners import IsRoaming
from chargeweave.roaming.pull import Partner as Connected
from chargeweave.roaming.shared import IS_VALID
from chargeweave.roaming.theirs import (
    DisplayText,
    FirstAnswer,
    Id,
    Location,
    SecondAnswer,
    Session,
)
from chargeweave.tenancy import InOrganisation, enter

log = logging.getLogger(__name__)

# Whatever a partner says, nobody waits longer than this for its station.
LONGEST = 600

type PartnerCommandStatus = Literal["waiting", "done", "refused", "unanswered"]


class StartThere(BaseModel):
    kind: Literal["start"]
    partner_id: UUID
    country_code: Country = Field(description="With the party, whose location it is.")
    party_id: Party
    location_id: Id
    evse_uid: Id
    connector_id: Id
    card_id: UUID


class StopThere(BaseModel):
    kind: Literal["stop"]
    partner_id: UUID
    country_code: Country = Field(description="With the party, whose session it is.")
    party_id: Party
    session_id: Id


type PartnerCommandIn = Annotated[StartThere | StopThere, Field(discriminator="kind")]


class PartnerCommandOut(BaseModel):
    id: UUID
    command: PartnerCommandIn
    status: PartnerCommandStatus = Field(
        description="`unanswered` doesn't mean that nothing happened, only that we weren't told."
    )
    answer: str | None = Field(description="OCPI's word for what the partner or its station said.")
    message: str | None = Field(description="What the partner said about it.")
    created_at: datetime


router = APIRouter(prefix="/organisations/{organisation_id}/partner-commands", tags=["Roaming"])
for_partners = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)


@router.post(
    "",
    status_code=201,
    operation_id="commandPartner",
    summary="Have a partner start or stop charging for one of our cards (owners and operators)",
    description="Waits for the partner's first answer. What its station says comes later: see "
    "`getPartnerCommand`. 409 `no_commands` if the partner takes none, `card_not_allowed` if the "
    "card may not charge at partners' stations, and `session_over`.",
    responses=problems(401, 403, 404, 409, 422),
)
async def command_partner(
    request: Request, roaming: IsRoaming, tenant: InOrganisation, body: PartnerCommandIn
) -> PartnerCommandOut:
    order_id = uuid7()
    async with tenant.as_operator() as db:
        partner = await db.scalar(
            select(Partner).where(
                Partner.organisation_id == tenant.id, Partner.id == body.partner_id
            )
        )
        if partner is None:
            raise not_found()
        url = endpoint_of(partner, "commands", "RECEIVER")
        if partner.state != "connected" or partner.their_token is None or url is None:
            raise Problem(409, "no_commands", "This partner takes no commands.")
        if isinstance(body, StartThere):
            name, said = "START_SESSION", await _start(db, tenant.id, body)
            tenant.record(db, "partner.start_asked", name=partner.name)
        else:
            name, said = "STOP_SESSION", await _stop(db, tenant.id, body)
            tenant.record(db, "partner.stop_asked", name=partner.name)
        organisation = await db.get_one(Organisation, tenant.id)
        # Saved before it is sent: the station can be quicker than the partner's first answer.
        db.add(
            PartnerOrder(
                id=order_id,
                organisation_id=tenant.id,
                partner_id=partner.id,
                command=body.model_dump(mode="json"),
                answer_by=datetime.now(UTC) + timedelta(seconds=PATIENCE + 5),
            )
        )
    said["response_url"] = f"{roaming.url}/{VERSION}/yours/commands/{order_id}"
    try:
        first = FirstAnswer.model_validate(
            await roaming.ask(
                "POST",
                f"{url.rstrip('/')}/{name}",
                roaming.open(partner.their_token),
                said,
                route(organisation, body.country_code, body.party_id),
            )
        )
        response, message, wait = first.result, _text(first.message), min(first.timeout, LONGEST)
    except Refused as error:
        log.warning("partner %s refused a command: %s", partner.id, error)
        response, message, wait = "REJECTED", None, 0
    except (PartnerError, ValidationError) as error:
        # It may have arrived all the same, and then there is a second answer.
        log.warning("partner %s didn't answer a command: %s", partner.id, error)
        response, message, wait = None, None, 0
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, tenant.id)
        order = await db.get_one(PartnerOrder, order_id, with_for_update=True)
        order.response = response
        order.answer_by = datetime.now(UTC) + timedelta(seconds=wait)
        if order.result is None:
            order.message = message
        return _out(order)


async def _start(db: AsyncSession, organisation_id: UUID, wanted: StartThere) -> dict[str, Any]:
    body = await _theirs(db, organisation_id, wanted, "location", wanted.location_id)
    place = Location.model_validate(body)
    # In OCPI it doesn't matter how an id is written, but the partner gets it as it writes it.
    found = [
        (evse.uid, connector.id)
        for evse in place.evses
        if evse.uid.lower() == wanted.evse_uid.lower() and evse.status != "REMOVED"
        for connector in evse.connectors
        if connector.id.lower() == wanted.connector_id.lower()
    ]
    if not found:
        raise not_found()
    card = await db.scalar(
        select(Card).where(Card.organisation_id == organisation_id, Card.id == wanted.card_id)
    )
    if card is None:
        raise not_found()
    if not await db.scalar(select(IS_VALID & Card.at_partners).where(Card.id == card.id)):
        raise Problem(409, "card_not_allowed", "This card may not charge at partners' stations.")
    evse_uid, connector_id = found[0]
    return {
        "token": await token_of(db, organisation_id, card, valid=True),
        "location_id": place.id,
        "evse_uid": evse_uid,
        "connector_id": connector_id,
    }


async def _stop(db: AsyncSession, organisation_id: UUID, wanted: StopThere) -> dict[str, Any]:
    body = await _theirs(db, organisation_id, wanted, "session", wanted.session_id)
    session = Session.model_validate(body)
    if session.end_date_time or session.status in ("COMPLETED", "INVALID"):
        raise Problem(409, "session_over", "This session is over.")
    return {"session_id": session.id}


async def _theirs(
    db: AsyncSession, organisation_id: UUID, wanted: StartThere | StopThere, kind: str, id_: str
) -> dict[str, Any]:
    whose = (wanted.country_code, wanted.party_id)
    key = (organisation_id, wanted.partner_id, kind, *whose, id_.lower())
    found = await db.get(PartnerObject, key)
    if found is None:
        raise not_found()
    return found.body


@router.get(
    "/{order_id}",
    operation_id="getPartnerCommand",
    summary="What became of a command to a partner",
    responses=problems(401, 403, 404, 422),
)
async def get_partner_command(tenant: InOrganisation, order_id: UUID) -> PartnerCommandOut:
    async with tenant.as_member() as (db, _):
        order = await db.scalar(
            select(PartnerOrder).where(
                PartnerOrder.organisation_id == tenant.id, PartnerOrder.id == order_id
            )
        )
        if order is None:
            raise not_found()
        return _out(order)


@for_partners.post(f"/{VERSION}/yours/commands/{{order}}")
async def take_answer(request: Request, asking: Connected, order: str) -> Response:
    """What the partner's station said."""
    said = check(SecondAnswer, await read_json(request))
    unknown = OcpiError(404, 2000, "There is no such command.")
    try:
        order_id = UUID(order)
    except ValueError:
        raise unknown from None
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        mine = (PartnerOrder.id == order_id) & (PartnerOrder.partner_id == asking.partner_id)
        if await db.scalar(select(PartnerOrder.id).where(mine)) is None:
            raise unknown
        # One that is sent again changes nothing.
        await db.execute(
            update(PartnerOrder)
            .where(mine, PartnerOrder.result.is_(None))
            .values(result=said.result, message=_text(said.message))
        )
    return answer()


def _text(message: list[DisplayText]) -> str | None:
    """In English if there is one: the word next to it is English as well."""
    english = [one.text for one in message if one.language.lower() == "en"]
    return next(iter([*english, *(one.text for one in message)]), None)


def _status(order: PartnerOrder) -> PartnerCommandStatus:
    if order.result is not None:
        said: dict[str, PartnerCommandStatus] = {"ACCEPTED": "done", "TIMEOUT": "unanswered"}
        return said.get(order.result, "refused")
    if order.response not in (None, "ACCEPTED"):
        return "refused"
    return "waiting" if datetime.now(UTC) < order.answer_by else "unanswered"


def _out(order: PartnerOrder) -> PartnerCommandOut:
    return PartnerCommandOut.model_validate(
        {
            "id": order.id,
            "command": order.command,
            "status": _status(order),
            "answer": order.result or order.response,
            "message": order.message,
            "created_at": order.created_at,
        }
    )
