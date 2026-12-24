"""The cards and apps that partners' drivers charge with. Partners send them, or are asked."""

import asyncio
import logging
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import AfterValidator, BaseModel, StringConstraints, ValidationError
from sqlalchemy import case, delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.models import Partner, PartnerToken
from chargeweave.roaming.handshake import VERSION, Country, Party, Roaming
from chargeweave.roaming.ocpi import Asking, OcpiError, Route, answer, check, read_json
from chargeweave.roaming.outside import PartnerError
from chargeweave.roaming.pull import Partner as Connected
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

EVERY = 60
# All tokens of a partner are fetched so often, or after a failure.
AGAIN = timedelta(days=1)
SOON = timedelta(minutes=15)
PAGE = 100
# Somebody whose list never ends has something wrong.
MOST = 1_000_000

type TokenType = Literal["AD_HOC_USER", "APP_USER", "OTHER", "RFID"]
type Id = Annotated[str, StringConstraints(min_length=1, max_length=36)]


def _utc(at: datetime) -> datetime:
    return at if at.tzinfo else at.replace(tzinfo=UTC)


class Token(BaseModel):
    country_code: Country
    party_id: Party
    uid: Annotated[str, StringConstraints(min_length=1, max_length=36, to_upper=True)]
    type: TokenType
    contract_id: Id
    visual_number: Annotated[str, StringConstraints(max_length=64)] | None = None
    issuer: Annotated[str, StringConstraints(max_length=64)]
    group_id: Id | None = None
    valid: bool
    whitelist: Literal["ALWAYS", "ALLOWED", "ALLOWED_OFFLINE", "NEVER"]
    language: Annotated[str, StringConstraints(max_length=2)] | None = None
    last_updated: Annotated[datetime, AfterValidator(_utc)]


router = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)

ONE = f"/{VERSION}/tokens/{{country}}/{{party}}/{{uid}}"
UNKNOWN_TOKEN = OcpiError(404, 2004, "There is no such token.")


@router.get(ONE)
async def get_token(
    request: Request, asking: Connected, country: str, party: str, uid: str
) -> Response:
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerToken, _key(request, asking, country, party, uid))
    if found is None:
        raise UNKNOWN_TOKEN
    return answer(found.body)


@router.put(ONE)
async def put_token(
    request: Request, asking: Connected, country: str, party: str, uid: str
) -> Response:
    key = _key(request, asking, country, party, uid)
    token = check(Token, await read_json(request))
    if key != _key_of(asking.organisation_id, asking.partner_id, token):
        raise OcpiError(400, 2001, "The address is of another token.")
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        if (token.country_code, token.party_id) not in await _parties(db, asking.partner_id):
            raise OcpiError(404, 2001, "You didn't say that you speak for this party.")
        await _save(db, asking.organisation_id, asking.partner_id, [token])
    return answer()


@router.patch(ONE)
async def patch_token(
    request: Request, asking: Connected, country: str, party: str, uid: str
) -> Response:
    key = _key(request, asking, country, party, uid)
    changes = await read_json(request)
    if not isinstance(changes, dict) or "last_updated" not in changes:
        raise OcpiError(400, 2001, "last_updated is missing.")
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        found = await db.get(PartnerToken, key, with_for_update=True)
        if found is None:
            raise UNKNOWN_TOKEN
        token = check(Token, {**found.body, **changes})
        if key != _key_of(asking.organisation_id, asking.partner_id, token):
            raise OcpiError(400, 2001, "A token can't become another one.")
        await _save(db, asking.organisation_id, asking.partner_id, [token])
    return answer()


type Key = tuple[UUID, UUID, str, str, str, str]


def _key(request: Request, asking: Asking, country: str, party: str, uid: str) -> Key:
    kind = request.query_params.get("type", "RFID").upper()
    names = (country.upper(), party.upper(), kind, uid.upper())
    return (asking.organisation_id, asking.partner_id, *names)


def _key_of(organisation_id: UUID, partner_id: UUID, token: Token) -> Key:
    names = (token.country_code, token.party_id, token.type, token.uid)
    return (organisation_id, partner_id, *names)


async def _parties(db: AsyncSession, partner_id: UUID) -> set[tuple[str, str]]:
    partner = await db.get_one(Partner, partner_id)
    return {(role["country_code"], role["party_id"]) for role in partner.roles}


async def _save(
    db: AsyncSession, organisation_id: UUID, partner_id: UUID, tokens: Iterable[Token]
) -> None:
    # The last one counts if a page has it twice, which one statement couldn't save.
    rows = {
        _key_of(organisation_id, partner_id, token): {
            "organisation_id": organisation_id,
            "partner_id": partner_id,
            **token.model_dump(include={"country_code", "party_id", "type", "uid", "valid"}),
            "whitelist": token.whitelist,
            "body": token.model_dump(mode="json", exclude_none=True),
            "changed_at": token.last_updated,
        }
        for token in tokens
    }
    if not rows:
        return
    new = insert(PartnerToken).values([rows[key] for key in sorted(rows)])
    names = ("valid", "whitelist", "body", "changed_at")
    # Messages can overtake each other. An older one only shows that the token still exists.
    newer = new.excluded.changed_at >= PartnerToken.changed_at
    changed = {
        name: case((newer, new.excluded[name]), else_=getattr(PartnerToken, name)) for name in names
    }
    key = ["organisation_id", "partner_id", "country_code", "party_id", "type", "uid"]
    await db.execute(
        new.on_conflict_do_update(index_elements=key, set_={**changed, "received_at": func.now()})
    )


class Reader:
    """Asks partners for all of their tokens."""

    def __init__(self, sessions: Sessions, roaming: Roaming) -> None:
        self._sessions = sessions
        self._roaming = roaming

    async def run(self) -> None:
        while True:
            try:
                await self.go_on()
            except UNREACHABLE as error:
                log.error("partners aren't asked for tokens without the database: %r", error)
            await asyncio.sleep(EVERY)

    async def go_on(self) -> None:
        async with self._sessions.begin() as db:
            found = await db.execute(
                text("SELECT organisation_id, partner_id FROM partners_to_ask_for_tokens()")
            )
            waiting = [(organisation_id, partner_id) for organisation_id, partner_id in found]
        for organisation_id, partner_id in waiting:
            try:
                await self._read(organisation_id, partner_id)
            except Exception:  # one of them must not hold up the others
                log.exception("the tokens of partner %s weren't fetched", partner_id)

    async def _read(self, organisation_id: UUID, partner_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            partner = await db.scalar(
                update(Partner)
                .where(
                    Partner.id == partner_id,
                    Partner.state == "connected",
                    Partner.tokens_at <= func.now(),
                )
                # Also when this server is gone before it is done.
                .values(tokens_at=func.now() + SOON)
                .returning(Partner)
            )
            if partner is None:  # another server was quicker
                return
            began = await db.scalar(select(func.now()))
            parties = await _parties(db, partner_id)
        try:
            await self._fetch(partner, parties)
        except PartnerError as error:
            log.warning("partner %s didn't give its tokens: %s", partner_id, error)
            return
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            # The list was complete, so the others aren't good any more.
            await db.execute(
                delete(PartnerToken).where(
                    PartnerToken.partner_id == partner_id, PartnerToken.received_at < began
                )
            )
            await db.execute(
                update(Partner)
                .where(Partner.id == partner_id, Partner.token_hash == partner.token_hash)
                .values(tokens_at=func.now() + AGAIN)
            )

    async def _fetch(self, partner: Partner, parties: set[tuple[str, str]]) -> None:
        base = next(
            endpoint["url"]
            for endpoint in partner.endpoints
            if (endpoint["identifier"], endpoint["role"]) == ("tokens", "SENDER")
        )
        their_token = self._roaming.open(partner.their_token or b"")
        offset, before = 0, None
        while offset < MOST:
            url = f"{base}{'&' if '?' in base else '?'}offset={offset}&limit={PAGE}"
            page = await self._roaming.ask("GET", url, their_token, None)
            if not isinstance(page, list):
                raise PartnerError("its tokens aren't a list")
            if not page:
                return
            if page == before:
                raise PartnerError("it gives the same page again and again")
            tokens = [token for one in page if (token := _read(one, parties))]
            if len(tokens) < len(page):
                log.warning(
                    "partner %s: %d tokens can't be used", partner.id, len(page) - len(tokens)
                )
            async with self._sessions.begin() as db:
                await enter(db, partner.organisation_id)
                await _save(db, partner.organisation_id, partner.id, tokens)
            offset, before = offset + len(page), page
        raise PartnerError("it has too many tokens")


def _read(one: Any, parties: set[tuple[str, str]]) -> Token | None:
    try:
        token = Token.model_validate(one)
    except ValidationError:
        return None
    return token if (token.country_code, token.party_id) in parties else None
