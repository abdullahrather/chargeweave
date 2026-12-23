"""Several gateways side by side, and noticing when one of them is gone.

A gateway that is stopped says so, one that crashed can't. So each gives a sign of life every few
seconds. When one stops doing that, its stations count as not connected until they are back, most
likely at another gateway.
"""

import asyncio
import logging
import time
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert

from chargeweave.changes import POWER, announce
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.models import Gateway

log = logging.getLogger(__name__)

EVERY = 3.0
# Without a sign of life.
PATIENCE = 12.0


async def give_sign(sessions: Sessions, gateway_id: UUID) -> None:
    async with sessions.begin() as db:
        new = insert(Gateway).values(id=gateway_id)
        await db.execute(
            new.on_conflict_do_update(index_elements=["id"], set_={"seen_at": func.now()})
        )


async def give_signs(sessions: Sessions, gateway_id: UUID) -> None:
    """The gateway's side, until it is cancelled."""
    while True:
        await asyncio.sleep(EVERY)
        try:
            await give_sign(sessions, gateway_id)
        except UNREACHABLE as error:
            log.error("no sign of life without the database: %r", error)


async def say_goodbye(sessions: Sessions, gateway_id: UUID) -> None:
    async with sessions.begin() as db:
        await db.execute(delete(Gateway).where(Gateway.id == gateway_id))


class Lookout:
    """The API server's side.

    It goes by how long it has seen the same sign itself. When the database was away, no gateway
    could give one, and that is no reason to give up on all of them.
    """

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
        self._signs: dict[UUID, tuple[datetime, float]] = {}

    async def run(self) -> None:
        while True:
            try:
                await self.look()
            except UNREACHABLE as error:
                self._signs.clear()
                log.error("can't see the gateways without the database: %r", error)
            await asyncio.sleep(EVERY)

    async def look(self) -> None:
        async with self._sessions.begin() as db:
            signs = (await db.execute(select(Gateway.id, Gateway.seen_at))).all()
        now = time.monotonic()
        before, self._signs = self._signs, {}
        for gateway_id, seen_at in signs:
            last, since = before.get(gateway_id, (None, now))
            if last != seen_at:
                since = now
            self._signs[gateway_id] = (seen_at, since)
            if now - since >= PATIENCE:
                await self._let_go(gateway_id, seen_at)

    async def _let_go(self, gateway_id: UUID, seen_at: datetime) -> None:
        async with self._sessions.begin() as db:
            rows = await db.execute(
                text("SELECT organisation_id, station_id FROM let_go_of_gateway(:id, :seen_at)"),
                {"id": gateway_id, "seen_at": seen_at},
            )
            stations = {(row.organisation_id, row.station_id) for row in rows}
            await announce(db, stations)
            # The other cars at their sites may get what theirs no longer do.
            await announce(db, stations, POWER)
        log.error("gateway %s is gone, and %d stations with it", gateway_id, len(stations))
