"""Asks partners for what they have: their drivers' cards, their stations and prices, and what our
drivers did there.

They also send each change themselves. This is for the first time, and for what got lost.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import ColumnElement, delete, func, select, text, true, update

from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.models import Partner, PartnerObject, PartnerToken
from chargeweave.roaming import elsewhere, their_bills, tokens
from chargeweave.roaming.handshake import Roaming, endpoint_of
from chargeweave.roaming.outside import PartnerError
from chargeweave.roaming.shown import moment
from chargeweave.roaming.theirs import Bill, Location, Session, Tariff
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

EVERY = 60
# It is asked so often, or after a failure.
AGAIN = timedelta(days=1)
SOON = timedelta(minutes=15)
# Clocks differ, and what is asked for twice does no harm.
OVERLAP = timedelta(hours=1)
# Somebody whose list never ends has something wrong.
MOST = 1_000_000

type Thing = tokens.Token | Bill | Location | Session | Tariff


@dataclass(frozen=True)
class Module:
    kind: type[Thing]
    save: Callable[..., Awaitable[None]]
    # Where they are, if what isn't in the list any more is to be deleted. If there is none, only
    # what changed since the last time is asked for.
    table: type[PartnerToken | PartnerObject] | None = None
    # Which rows of it.
    which: ColumnElement[bool] | None = None
    # So many at once.
    page: int = 100


# By their names in OCPI, which are also in the partner's columns with when it is asked again.
MODULES = {
    "tokens": Module(tokens.Token, tokens.save, PartnerToken),
    # A location can have hundreds of charging points.
    "locations": Module(
        Location, elsewhere.save, PartnerObject, PartnerObject.kind == "location", page=20
    ),
    "tariffs": Module(Tariff, elsewhere.save, PartnerObject, PartnerObject.kind == "tariff"),
    "sessions": Module(Session, elsewhere.save),
    "cdrs": Module(Bill, their_bills.save),
}


class Reader:
    def __init__(self, sessions: Sessions, roaming: Roaming) -> None:
        self._sessions = sessions
        self._roaming = roaming

    async def run(self) -> None:
        while True:
            try:
                await self.go_on()
            except UNREACHABLE as error:
                log.error("partners aren't asked for anything without the database: %r", error)
            await asyncio.sleep(EVERY)

    async def go_on(self) -> None:
        async with self._sessions.begin() as db:
            found = await db.execute(
                text("SELECT organisation_id, partner_id, module FROM partners_to_ask()")
            )
            waiting = [
                (organisation_id, partner_id, name) for organisation_id, partner_id, name in found
            ]
        for organisation_id, partner_id, name in waiting:
            try:
                await self._read(organisation_id, partner_id, name)
            except Exception:  # one of them must not hold up the others
                log.exception("the %s of partner %s weren't fetched", name, partner_id)

    async def _read(self, organisation_id: UUID, partner_id: UUID, name: str) -> None:
        module, due_at = MODULES[name], f"{name}_at"
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            partner = await db.scalar(
                update(Partner)
                .where(
                    Partner.id == partner_id,
                    Partner.state == "connected",
                    getattr(Partner, due_at) <= func.now(),
                )
                # Also when this server is gone before it is done.
                .values({due_at: func.now() + SOON})
                .returning(Partner)
            )
            if partner is None:  # another server was quicker
                return
            began = await db.scalar(select(func.now()))
            parties = await tokens.parties_of(db, partner_id)
        since = None
        if module.table is None:
            since = (getattr(partner, f"{name}_until") or partner.connected_at) - OVERLAP
        try:
            all_read = await self._fetch(partner, parties, name, module, since)
        except PartnerError as error:
            log.warning("partner %s didn't give its %s: %s", partner_id, name, error)
            return
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            done: dict[str, Any] = {due_at: func.now() + AGAIN}
            if module.table:
                # The list was complete, so the others aren't there any more.
                await db.execute(
                    delete(module.table).where(
                        module.which if module.which is not None else true(),
                        module.table.partner_id == partner_id,
                        module.table.received_at < began,
                    )
                )
            elif all_read:  # else those that can't be used are asked for again, see the log
                done[f"{name}_until"] = began
            await db.execute(
                update(Partner)
                .where(Partner.id == partner_id, Partner.token_hash == partner.token_hash)
                .values(done)
            )

    async def _fetch(
        self,
        partner: Partner,
        parties: set[tuple[str, str]],
        name: str,
        module: Module,
        since: datetime | None,
    ) -> bool:
        """Whether all of them could be used."""
        base = endpoint_of(partner, name, "SENDER") or ""
        their_token = self._roaming.open(partner.their_token or b"")
        asked = {"date_from": moment(since.astimezone(UTC))} if since else {}
        offset, before, all_read = 0, None, True
        while offset < MOST:
            query = urlencode({**asked, "offset": offset, "limit": module.page})
            url = f"{base}{'&' if '?' in base else '?'}{query}"
            page = await self._roaming.ask("GET", url, their_token, None)
            if not isinstance(page, list):
                raise PartnerError(f"its {name} aren't a list")
            if not page:
                return all_read
            if page == before:
                raise PartnerError("it gives the same page again and again")
            things = [thing for one in page if (thing := _read(module.kind, one, parties))]
            if len(things) < len(page):
                all_read = False
                log.warning(
                    "partner %s: %d %s can't be used", partner.id, len(page) - len(things), name
                )
            async with self._sessions.begin() as db:
                await enter(db, partner.organisation_id)
                await module.save(db, partner.organisation_id, partner.id, things)
            offset, before = offset + len(page), page
        raise PartnerError(f"it has too many {name}")


def _read(kind: type[Thing], one: Any, parties: set[tuple[str, str]]) -> Thing | None:
    try:
        thing = kind.model_validate(one)
    except ValidationError:
        return None
    return thing if (thing.country_code, thing.party_id) in parties else None
