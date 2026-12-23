"""A connected charging station in the database."""

import contextlib
import hmac
import logging
from collections.abc import AsyncIterator
from uuid import UUID, uuid7

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.gateway.events import Booted, ConnectorStatus, Event, StationStatus
from chargeweave.models import Connector, Station, StationMessage
from chargeweave.security import hash_token
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)


class ConnectionEndedError(Exception):
    """The station was deleted, got a new password, or has connected again in the meantime."""


class ConnectedStation:
    def __init__(self, sessions: Sessions, organisation_id: UUID, station_id: UUID) -> None:
        self._sessions = sessions
        self._organisation_id = organisation_id
        self.id = station_id
        self._connection_id = uuid7()

    @contextlib.asynccontextmanager
    async def _begin(self) -> AsyncIterator[AsyncSession]:
        async with self._sessions.begin() as db:
            await enter(db, self._organisation_id)
            yield db

    async def connected(self, ocpp_version: str) -> None:
        """Takes the station over from an earlier connection, which ends at its next message."""
        async with self._begin() as db:
            await db.execute(
                update(Station)
                .where(Station.id == self.id)
                .values(
                    connection_id=self._connection_id,
                    last_seen_at=func.now(),
                    ocpp_version=ocpp_version,
                )
            )

    async def disconnected(self) -> None:
        async with self._begin() as db:
            await db.execute(
                update(Station)
                .where(Station.id == self.id, Station.connection_id == self._connection_id)
                .values(connection_id=None)
            )

    async def received(self, message: str | None) -> None:
        """Notes a sign of life, and saves the message before anything is done with it."""
        async with self._begin() as db:
            await self._note_sign_of_life(db)
            if message is not None:
                self._save(db, message, from_station=True)

    async def sent(self, message: str) -> None:
        async with self._begin() as db:
            self._save(db, message, from_station=False)

    async def apply(self, event: Event) -> None:
        async with self._begin() as db:
            match event:
                case Booted():
                    await self._change(
                        db,
                        vendor=event.vendor,
                        model=event.model,
                        serial_number=event.serial_number,
                        firmware_version=event.firmware_version,
                    )
                case StationStatus():
                    await self._change(db, status=event.status, error=event.error)
                case ConnectorStatus():
                    new = insert(Connector).values(
                        organisation_id=self._organisation_id,
                        station_id=self.id,
                        evse=event.evse,
                        connector=event.connector,
                        status=event.status,
                        error=event.error,
                    )
                    await db.execute(
                        new.on_conflict_do_update(
                            index_elements=[
                                Connector.station_id,
                                Connector.evse,
                                Connector.connector,
                            ],
                            set_={
                                "status": new.excluded.status,
                                "error": new.excluded.error,
                                "updated_at": func.now(),
                            },
                        )
                    )

    async def _note_sign_of_life(self, db: AsyncSession) -> None:
        still_ours = await db.scalar(
            update(Station)
            .where(Station.id == self.id, Station.connection_id == self._connection_id)
            .values(last_seen_at=func.now())
            .returning(Station.id)
        )
        if still_ours is None:
            raise ConnectionEndedError

    async def _change(self, db: AsyncSession, **values: str | None) -> None:
        await db.execute(update(Station).where(Station.id == self.id).values(**values))

    def _save(self, db: AsyncSession, message: str, *, from_station: bool) -> None:
        db.add(
            StationMessage(
                organisation_id=self._organisation_id,
                station_id=self.id,
                from_station=from_station,
                # PostgreSQL can't store this character, and no valid message has it.
                content=message.replace("\x00", "\ufffd"),
            )
        )


async def sign_in(
    sessions: Sessions, organisation_id: UUID, identity: str, password: str
) -> ConnectedStation | None:
    """The station with this identity in the organisation, if the password is right."""
    async with sessions.begin() as db:
        await enter(db, organisation_id)
        found = (
            await db.execute(
                select(Station.id, Station.password_hash).where(
                    Station.organisation_id == organisation_id, Station.identity == identity
                )
            )
        ).one_or_none()
    # A fast hash is enough: the server makes these passwords, 24 random bytes each. A slow one
    # would hold up everyone when thousands of stations reconnect at once.
    if found is None or not hmac.compare_digest(found.password_hash, hash_token(password)):
        return None
    return ConnectedStation(sessions, organisation_id, found.id)
