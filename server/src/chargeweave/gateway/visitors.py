"""Drivers of roaming partners who hold their card to one of our stations."""

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from urllib.parse import quote
from uuid import UUID

from pydantic import BaseModel, StringConstraints, ValidationError
from sqlalchemy import delete, false, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.gateway.permission import Permission
from chargeweave.models import (
    ChargingSession,
    Connector,
    Organisation,
    Partner,
    PartnerPermission,
    PartnerToken,
    Site,
    Station,
)
from chargeweave.prices import MARKET
from chargeweave.roaming import shown
from chargeweave.roaming.handshake import Roaming, endpoint_of, route
from chargeweave.roaming.outside import PartnerError, Refused

log = logging.getLogger(__name__)

# The driver stands in front of the station, and the station waits as well.
PATIENCE = 8
# A yes is good for so long, for the driver to plug in.
LIFETIME = timedelta(minutes=10)
# A station that was offline tells us of starts later. The yes from then still counts, up to this.
LATE = timedelta(days=1)

type Method = Literal["AUTH_REQUEST", "WHITELIST"]
type Begin = Callable[[], AbstractAsyncContextManager[AsyncSession]]


class Place(BaseModel):
    evse_uids: list[str] = []


class Answer(BaseModel):
    """What a partner says about one of its tokens."""

    allowed: Literal["ALLOWED", "BLOCKED", "EXPIRED", "NO_CREDIT", "NOT_ALLOWED"]
    location: Place | None = None
    authorization_reference: Annotated[str, StringConstraints(max_length=36)] | None = None


@dataclass(frozen=True)
class Question:
    partner: Partner
    organisation: Organisation
    site_id: UUID
    evses: list[str]


class Visitors:
    """Decides for one station."""

    def __init__(
        self, begin: Begin, roaming: Roaming | None, organisation_id: UUID, station_id: UUID
    ) -> None:
        self._begin = begin
        self._roaming = roaming
        self._organisation_id = organisation_id
        self._station_id = station_id

    async def permission(self, number: str) -> Permission | None:
        """Nothing if no partner has such a card, or partners don't know of this station."""
        async with self._begin() as db:
            token = await self._token(db, number)
            if token is None:
                return None
            session = await self._new_session(db, token.uid)
            if await self._was_allowed(db, token, session):
                return _accepted()
            if token.whitelist in ("ALWAYS", "ALLOWED"):
                if not token.valid:
                    return Permission("blocked")
                await self._allow(db, token, "WHITELIST", None)
                return _accepted()
            question = await self._question(db, token, session)
        # Without a transaction, which would be open for as long as the partner takes.
        method: Method = "AUTH_REQUEST"
        reference = None
        try:
            answer = await self._ask(token, question)
        except Refused as error:
            log.warning("partner %s doesn't know its token: %s", token.partner_id, error)
            return Permission("unknown")
        except PartnerError as error:
            log.warning("partner %s wasn't asked about a token: %s", token.partner_id, error)
            if token.whitelist != "ALLOWED_OFFLINE":
                return Permission("unknown")
            if not token.valid:
                return Permission("blocked")
            method = "WHITELIST"
        else:
            verdict = _verdict(answer, question.evses)
            if verdict != "accepted":
                return Permission(verdict)
            reference = answer.authorization_reference
        async with self._begin() as db:
            partner = await db.get(Partner, token.partner_id)
            if partner is None or partner.state != "connected":
                return Permission("unknown")
            await self._allow(db, token, method, reference)
        return _accepted()

    async def _token(self, db: AsyncSession, uid: str) -> PartnerToken | None:
        shared = (
            select(Station.id)
            .join(Site, Site.id == Station.site_id)
            .where(
                Station.id == self._station_id,
                Station.plug.is_not(None),
                Site.roaming_address.is_not(None),
                Site.latitude.is_not(None),
            )
        )
        found: PartnerToken | None = await db.scalar(
            select(PartnerToken)
            .join(Partner, Partner.id == PartnerToken.partner_id)
            .where(
                PartnerToken.organisation_id == self._organisation_id,
                PartnerToken.uid == uid.upper(),
                # The others aren't cards. Partners start those with a command.
                PartnerToken.type == "RFID",
                Partner.state == "connected",
                shared.exists(),
            )
            # Two partners can have the same one, for example a network and the hub that it is in.
            .order_by(PartnerToken.valid.desc(), Partner.connected_at, Partner.id)
            .limit(1)
        )
        return found

    async def _new_session(self, db: AsyncSession, uid: str) -> ChargingSession | None:
        """The one that this is about, if it has begun: OCPP 1.6 asks and starts in one message."""
        found: ChargingSession | None = await db.scalar(
            select(ChargingSession)
            .where(
                ChargingSession.station_id == self._station_id,
                ChargingSession.card_number == uid,
                ChargingSession.partner_permission_id.is_(None),
                ChargingSession.ended_at.is_(None),
                ~ChargingSession.abandoned,
            )
            .order_by(ChargingSession.id.desc())
            .limit(1)
        )
        return found

    async def _was_allowed(
        self, db: AsyncSession, token: PartnerToken, session: ChargingSession | None
    ) -> bool:
        """A driver who holds the card to it twice, plugs in or stops isn't asked about again."""
        now = datetime.now(UTC)
        since = now - LIFETIME
        if session:
            since = max(min(now, session.started_at) - LIFETIME, now - LATE)
        used = select(ChargingSession.id).where(
            ChargingSession.organisation_id == self._organisation_id,
            ChargingSession.partner_permission_id == PartnerPermission.id,
        )
        over = used.where(ChargingSession.ended_at.is_not(None) | ChargingSession.abandoned)
        # Not if the token was taken back since. But whoever charges already may still stop.
        fresh = (PartnerPermission.given_at >= since) & ~used.exists() if token.valid else false()
        goes_on = used.exists() & ~over.exists()
        given = await db.scalar(
            select(PartnerPermission.id)
            .where(
                PartnerPermission.station_id == self._station_id,
                PartnerPermission.partner_id == token.partner_id,
                PartnerPermission.country_code == token.country_code,
                PartnerPermission.party_id == token.party_id,
                PartnerPermission.uid == token.uid,
                # Every session needs a yes of its own.
                fresh if session else or_(fresh, goes_on),
            )
            .order_by(PartnerPermission.given_at.desc())
            .limit(1)
        )
        if given and session:
            session.partner_permission_id = given
        return given is not None

    async def _allow(
        self, db: AsyncSession, token: PartnerToken, method: Method, reference: str | None
    ) -> None:
        # What nobody used isn't kept.
        await db.execute(
            delete(PartnerPermission).where(
                PartnerPermission.station_id == self._station_id,
                PartnerPermission.given_at < func.now() - LATE - LIFETIME,
                ~select(ChargingSession.id)
                .where(
                    ChargingSession.organisation_id == self._organisation_id,
                    ChargingSession.partner_permission_id == PartnerPermission.id,
                )
                .exists(),
            )
        )
        given = PartnerPermission(
            organisation_id=self._organisation_id,
            partner_id=token.partner_id,
            station_id=self._station_id,
            country_code=token.country_code,
            party_id=token.party_id,
            type=token.type,
            uid=token.uid,
            contract_id=token.body["contract_id"],
            method=method,
            reference=reference,
            place=await self._place(db),
        )
        db.add(given)
        await db.flush()
        # It may have begun while the partner was asked.
        session = await self._new_session(db, token.uid)
        if session:
            await db.execute(
                update(ChargingSession)
                .where(ChargingSession.id == session.id)
                .values(partner_permission_id=given.id)
            )

    async def _place(self, db: AsyncSession) -> dict[str, Any]:
        station = await db.get_one(Station, self._station_id)
        site = await db.get_one(Site, station.site_id)
        organisation = await db.get_one(Organisation, self._organisation_id)
        address = shown.RoamingAddress.model_validate(site.roaming_address)
        assert site.latitude is not None  # noqa: S101  # no site is shared without
        assert site.longitude is not None  # noqa: S101
        assert station.plug is not None  # noqa: S101  # see _token
        assert station.kilowatts is not None  # noqa: S101
        number = shown.station_number(
            organisation.roaming_country, organisation.roaming_party, station.guest_code
        )
        location = shown.location(site.name, address, site.latitude, site.longitude, MARKET.key)
        return shown.place(site.id, location, number, station.plug, station.kilowatts)

    async def _question(
        self, db: AsyncSession, token: PartnerToken, session: ChargingSession | None
    ) -> Question:
        station = await db.get_one(Station, self._station_id)
        if session and session.evse is not None:
            evses = [session.evse]
        else:
            evses = list(
                await db.scalars(
                    select(Connector.evse)
                    .where(Connector.station_id == self._station_id)
                    .distinct()
                    .order_by(Connector.evse)
                )
            )
        return Question(
            partner=await db.get_one(Partner, token.partner_id),
            organisation=await db.get_one(Organisation, self._organisation_id),
            site_id=station.site_id,
            evses=[str(shown.evse_uid(station.id, station.site_id, evse)) for evse in evses],
        )

    async def _ask(self, token: PartnerToken, question: Question) -> Answer:
        base = endpoint_of(question.partner, "tokens", "SENDER")
        if self._roaming is None or base is None:
            raise PartnerError("there is no way to ask it")
        where = {"location_id": str(question.site_id), "evse_uids": question.evses}
        try:
            async with asyncio.timeout(PATIENCE):
                said = await self._roaming.ask(
                    "POST",
                    f"{base.rstrip('/')}/{quote(token.uid, safe='')}/authorize?type={token.type}",
                    self._roaming.open(question.partner.their_token or b""),
                    where,
                    route(question.organisation, token.country_code, token.party_id),
                )
        except TimeoutError as error:
            raise PartnerError("it takes too long") from error
        try:
            return Answer.model_validate(said)
        except ValidationError as error:
            raise PartnerError("its answer isn't as OCPI wants it") from error


def _accepted() -> Permission:
    # The station may keep it in mind, but not for longer than it is good for.
    return Permission("accepted", datetime.now(UTC) + LIFETIME)


def _verdict(
    answer: Answer, evses: list[str]
) -> Literal["accepted", "blocked", "expired", "unknown"]:
    if answer.allowed == "BLOCKED":
        return "blocked"
    if answer.allowed == "EXPIRED":
        return "expired"
    if answer.allowed != "ALLOWED":
        return "unknown"
    # It may allow only some of the charging points.
    allowed = {uid.lower() for uid in answer.location.evse_uids} if answer.location else set()
    return "unknown" if allowed and evses and allowed.isdisjoint(evses) else "accepted"
