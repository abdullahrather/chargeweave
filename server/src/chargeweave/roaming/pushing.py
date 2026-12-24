"""Tells partners what changed at our charging points and prices.

No message is kept and sent again later, as OCPI advises against it. A partner that couldn't be
reached gets what is so by then, for everything that changed since it was last told.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.models import Organisation, Partner, RoamingObject
from chargeweave.roaming.handshake import Roaming, endpoint_of, route
from chargeweave.roaming.outside import PartnerError, Refused
from chargeweave.roaming.shared import Json, card_of, evse_of, locations_of, plain, refresh
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

EVERY = 5
# Of the partners, so that a slow one doesn't hold up the others.
AT_ONCE = 10
# Of what changed, and seconds. After that it is the turn of the others.
MOST = 200
LONGEST = 60
# Another server may take over then, because the one that told the partner is gone.
LEASE = timedelta(minutes=5)
PATIENCE = [timedelta(seconds=30 * 2**failures) for failures in range(8)]  # up to an hour


@dataclass(frozen=True)
class News:
    """One request. If the partner refuses it, `instead` is what it may understand."""

    updated_at: datetime
    method: str
    module: str
    # Empty for a new bill, which has no address of its own.
    path: str
    body: Json | None
    instead: News | None = None
    # The country and party whose driver it is about. Else it is for all of the partner's.
    to: tuple[str, str] | None = None


class Pusher:
    def __init__(self, sessions: Sessions, roaming: Roaming) -> None:
        self._sessions = sessions
        self._roaming = roaming

    async def run(self) -> None:
        while True:
            try:
                await self.go_on()
            except UNREACHABLE as error:
                log.error("partners aren't told anything without the database: %r", error)
            await asyncio.sleep(EVERY)

    async def go_on(self) -> None:
        async with self._sessions.begin() as db:
            found = await db.execute(
                text("SELECT organisation_id, partner_id FROM partners_to_tell()")
            )
            waiting = [(organisation_id, partner_id) for organisation_id, partner_id in found]
        turns = asyncio.Semaphore(AT_ONCE)

        async def careful(organisation_id: UUID, partner_id: UUID) -> None:
            async with turns:
                try:
                    await self._tell(organisation_id, partner_id)
                except Exception:  # one of them must not hold up the others
                    log.exception("the partner %s wasn't told anything", partner_id)

        await asyncio.gather(*(careful(*one) for one in waiting))

    async def _tell(self, organisation_id: UUID, partner_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            partner = await db.scalar(
                update(Partner)
                .where(
                    Partner.id == partner_id,
                    Partner.state == "connected",
                    Partner.push_at <= func.now(),
                )
                .values(push_at=func.now() + LEASE)
                .returning(Partner)
            )
            if partner is None:  # another server was quicker
                return
            await refresh(db, organisation_id)
            organisation = await db.get_one(Organisation, organisation_id)
            all_news = await _news(db, organisation, partner)
        until, trouble = await self._send(partner, organisation, all_news)
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            wait = timedelta()
            if trouble:
                log.warning("partner %s couldn't be told what changed: %s", partner_id, trouble)
                wait = PATIENCE[min(partner.push_failures, len(PATIENCE) - 1)]
            changed: dict[str, Any] = {
                "push_at": func.now() + wait,
                "push_failures": partner.push_failures + 1 if trouble else 0,
            }
            if until:
                changed["pushed_until"] = until
            await db.execute(
                # It may have introduced itself anew meanwhile. Then all of this is out of date.
                update(Partner)
                .where(Partner.id == partner_id, Partner.token_hash == partner.token_hash)
                .values(changed)
            )

    async def _send(
        self, partner: Partner, organisation: Organisation, all_news: list[News]
    ) -> tuple[datetime | None, PartnerError | None]:
        """Until when it knows everything now, and why it doesn't know the rest."""
        until: datetime | None = None
        whole: set[str] = set()
        began = time.monotonic()
        try:
            token = self._roaming.open(partner.their_token or b"")
            for one in all_news:
                if time.monotonic() - began > LONGEST:
                    break
                if one.instead is None or one.instead.path not in whole:
                    try:
                        await self._ask(partner, token, organisation, one)
                    except Refused as error:
                        if one.instead:
                            whole.add(one.instead.path)
                            await self._try(partner, token, organisation, one.instead)
                        else:
                            log.warning("partner %s: %s %s", partner.id, one.path, error)
                    if one.module == "locations" and not one.instead:
                        whole.add(one.path)
                until = one.updated_at
        except PartnerError as error:
            return until, error
        return until, None

    async def _try(
        self, partner: Partner, token: str, organisation: Organisation, one: News
    ) -> None:
        try:
            await self._ask(partner, token, organisation, one)
        except Refused as error:
            # It would refuse it the next time, too.
            log.warning("partner %s: %s %s", partner.id, one.path, error)

    async def _ask(
        self, partner: Partner, token: str, organisation: Organisation, one: News
    ) -> None:
        base = endpoint_of(partner, one.module, "RECEIVER")
        if base:
            url = f"{base.rstrip('/')}/{one.path}" if one.path else base
            headers = route(organisation, *(one.to or party_of(partner, "EMSP")))
            await self._roaming.ask(one.method, url, token, one.body, headers)


def party_of(partner: Partner, role: str) -> tuple[str, str]:
    """Of several parties of a partner, the one that has the drivers (EMSP) or stations (CPO)."""
    to = min(partner.roles, key=lambda one: one["role"] != role)
    return to["country_code"], to["party_id"]


async def _news(db: AsyncSession, organisation: Organisation, partner: Partner) -> list[News]:
    """In the order in which it changed."""
    since = partner.pushed_until or partner.connected_at
    found = list(
        await db.scalars(
            select(RoamingObject)
            .where(
                RoamingObject.organisation_id == organisation.id,
                RoamingObject.updated_at > since,
                RoamingObject.partner_id.is_(None) | (RoamingObject.partner_id == partner.id),
            )
            .order_by(RoamingObject.updated_at)
            # Several can have the same time. The next turn begins after it.
            .fetch(MOST, with_ties=True)
        )
    )
    ours = {"country_code": organisation.roaming_country, "party_id": organisation.roaming_party}
    base = f"{organisation.roaming_country}/{organisation.roaming_party}"
    places = {one.location_id or one.id for one in found if one.kind in ("location", "evse")}
    rows = list(
        await db.scalars(
            select(RoamingObject).where(
                RoamingObject.organisation_id == organisation.id,
                RoamingObject.kind == "location",
                RoamingObject.id.in_(places),
            )
        )
    )
    locations = {
        location["id"]: location for location in await locations_of(db, rows, ours, gone_too=True)
    }
    news = []
    for one in found:
        at, path = one.updated_at, f"{base}/{one.id}"
        if one.kind == "token":
            path = f"{base}/{quote(one.body['uid'], safe='')}?type=RFID"
            to = party_of(partner, "CPO")
            news.append(News(at, "PUT", "tokens", path, card_of(one, ours), to=to))
        elif one.kind == "tariff" and one.removed:
            news.append(News(at, "DELETE", "tariffs", path, None))
        elif one.kind == "tariff":
            news.append(News(at, "PUT", "tariffs", path, plain(one, ours)))
        elif one.kind in ("session", "cdr"):
            driver = one.body["cdr_token"]
            to = (driver["country_code"], driver["party_id"])
            if one.kind == "session":
                news.append(News(at, "PUT", "sessions", path, plain(one, ours), to=to))
            else:
                news.append(News(at, "POST", "cdrs", "", plain(one, ours), to=to))
        else:
            place = str(one.location_id or one.id)
            whole = News(at, "PUT", "locations", f"{base}/{place}", locations[place])
            if one.kind == "evse":
                path = f"{base}/{place}/{one.id}"
                news.append(News(at, "PUT", "locations", path, evse_of(one), whole))
            else:
                news.append(whole)
    return news
