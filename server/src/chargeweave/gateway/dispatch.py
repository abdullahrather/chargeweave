"""Passes commands and changed cards on to the stations that are connected here."""

import asyncio
import logging
from uuid import UUID

import psycopg
from ocpp.exceptions import NotImplementedError as NotImplementedCallError
from ocpp.exceptions import NotSupportedError, OCPPError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from websockets import ConnectionClosed

from chargeweave.background import Background
from chargeweave.cards import CHANNEL as CARDS
from chargeweave.commands import CHANNEL, COMMAND, LIFETIME, CommandStatus, StopCharging
from chargeweave.database import Sessions
from chargeweave.gateway.card_lists import CardLists
from chargeweave.gateway.link import Link
from chargeweave.models import ChargingSession, StationCommand
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

STATUSES: dict[str, CommandStatus] = {
    "Accepted": "accepted",
    "Unlocked": "accepted",
    "Scheduled": "scheduled",
    "NotSupported": "not_supported",
}


class Dispatcher:
    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions
        self._links: dict[UUID, Link] = {}
        self._background = Background()
        self._card_lists = CardLists(sessions)

    def connected(self, link: Link) -> None:
        self._links[link.station.id] = link

    def disconnected(self, link: Link) -> None:
        # A newer connection of the station may have taken its place.
        if self._links.get(link.station.id) is link:
            del self._links[link.station.id]

    def ready(self, link: Link) -> None:
        """The station has been answered, so it listens too."""
        self._background.run("sending cards", self._card_lists.bring_up_to_date(link))

    async def finish(self) -> None:
        """Waits until every command that was sent has a result."""
        await self._background.finish()

    async def listen(self, database_url: str, ready: asyncio.Event) -> None:
        """Waits for commands until it is cancelled. Comes back when the database does."""
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(
                    database_url, autocommit=True, connect_timeout=5, keepalives_idle=30
                ) as connection:
                    await connection.execute(f"LISTEN {CHANNEL}")
                    await connection.execute(f"LISTEN {CARDS}")
                    ready.set()
                    async for notification in connection.notifies():
                        if notification.channel == CARDS:
                            self._hear_of_cards(UUID(notification.payload))
                        else:
                            self._hear(notification.payload)
            except psycopg.OperationalError as error:
                log.error("can't hear commands, trying again: %r", error)
            await asyncio.sleep(1)

    def _hear(self, payload: str) -> None:
        organisation_id, station_id, command_id = (UUID(part) for part in payload.split())
        if link := self._links.get(station_id):
            self._background.run("a command", self._pass_on(link, organisation_id, command_id))

    def _hear_of_cards(self, organisation_id: UUID) -> None:
        for link in self._links.values():
            if link.station.organisation_id == organisation_id:
                self.ready(link)

    async def _pass_on(self, link: Link, organisation_id: UUID, command_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            # Claiming it in one step, so it is never sent twice.
            stored = await db.scalar(
                update(StationCommand)
                .where(
                    StationCommand.id == command_id,
                    StationCommand.status == "waiting",
                    StationCommand.created_at > func.now() - LIFETIME,
                )
                .values(status="sent")
                .returning(StationCommand.command)
            )
            if stored is None:
                return
            command = COMMAND.validate_python(stored)
            transaction_id = (
                await _transaction_id(db, command) if isinstance(command, StopCharging) else None
            )

        status: CommandStatus
        try:
            answer = (
                await link.stop(transaction_id)
                if transaction_id
                else await link.command(command_id, command)
            )
            status = STATUSES.get(answer, "rejected")
        except (NotSupportedError, NotImplementedCallError) as error:
            status, answer = "not_supported", error.code
        except OCPPError as error:
            status, answer = "rejected", error.code
        except TimeoutError, ConnectionClosed:
            status, answer = "unanswered", None
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            await db.execute(
                update(StationCommand)
                .where(StationCommand.id == command_id)
                .values(status=status, answer=answer)
            )


async def _transaction_id(db: AsyncSession, command: StopCharging) -> str | None:
    return await db.scalar(
        select(ChargingSession.transaction_id).where(ChargingSession.id == command.session_id)
    )
