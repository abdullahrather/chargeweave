"""A connected charging station in the database."""

import contextlib
import hmac
import logging
from collections.abc import AsyncIterator, Iterable
from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Sessions
from chargeweave.gateway.events import (
    OCCUPIED,
    Booted,
    ConnectorStatus,
    Event,
    SessionReport,
    StationStatus,
)
from chargeweave.gateway.meter import Reading
from chargeweave.models import ChargingSession, Connector, Station, StationMessage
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
                    await self._set_connector(db, event)
                case SessionReport():
                    await self._report(db, event)

    async def start_numbered_session(
        self, evse: int, connector: int, at: datetime, meter_wh: int
    ) -> int:
        """A session in OCPP 1.6, where the server gives it a number.

        A station that got no answer reports the start again, and gets the same number.
        """
        async with self._begin() as db:
            # One at a time per station, so that no number is given out twice.
            await db.execute(select(Station.id).where(Station.id == self.id).with_for_update())
            known = await db.scalar(
                select(ChargingSession.number).where(
                    ChargingSession.station_id == self.id,
                    ChargingSession.number.is_not(None),
                    ChargingSession.evse == evse,
                    ChargingSession.connector == connector,
                    ChargingSession.started_at == at,
                )
            )
            if known is not None:
                return known
            last = await db.scalar(
                select(func.max(ChargingSession.number)).where(
                    ChargingSession.station_id == self.id
                )
            )
            number = (last or 0) + 1
            db.add(
                ChargingSession(
                    organisation_id=self._organisation_id,
                    station_id=self.id,
                    transaction_id=str(number),
                    number=number,
                    evse=evse,
                    connector=connector,
                    started_at=at,
                    meter_start_wh=meter_wh,
                    meter_wh=meter_wh,
                    measured_at=at,
                )
            )
            return number

    async def _set_connector(self, db: AsyncSession, event: ConnectorStatus) -> None:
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
                index_elements=[Connector.station_id, Connector.evse, Connector.connector],
                set_={
                    "status": new.excluded.status,
                    "error": new.excluded.error,
                    "updated_at": func.now(),
                },
                # "Occupied" says less than what the session has told already.
                where=(new.excluded.status != "occupied") | Connector.status.not_in(OCCUPIED),
            )
        )

    async def _report(self, db: AsyncSession, report: SessionReport) -> None:
        session = await db.scalar(
            select(ChargingSession)
            .where(
                ChargingSession.station_id == self.id,
                ChargingSession.transaction_id == report.transaction_id,
            )
            .with_for_update()
        )
        if session is None:
            if not report.may_be_first:
                log.warning("station %s reports on a session nobody knows", self.id)
                return
            session = ChargingSession(
                organisation_id=self._organisation_id,
                station_id=self.id,
                transaction_id=report.transaction_id,
                started_at=report.at,
            )
            db.add(session)
        session.started_at = min(session.started_at, report.at)
        if report.evse is not None:
            session.evse = report.evse
        if report.connector is not None:
            session.connector = report.connector
        _measure(session, report.readings)
        if report.ended:
            session.ended_at, session.stop_reason = report.at, report.stop_reason
            session.power_w = None

        status = "finishing" if report.ended else report.status
        if status and session.evse is not None:
            # At the end the car may have left already.
            changeable = OCCUPIED if report.ended else (*OCCUPIED, "available", "reserved")
            connector = update(Connector).where(
                Connector.station_id == self.id,
                Connector.evse == session.evse,
                Connector.status.in_(changeable),
                Connector.status != status,
            )
            if session.connector is not None:
                connector = connector.where(Connector.connector == session.connector)
            await db.execute(connector.values(status=status, updated_at=func.now()))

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


def _measure(session: ChargingSession, readings: Iterable[Reading]) -> None:
    for reading in readings:
        if session.meter_start_wh is None:
            session.meter_start_wh = reading.energy_wh
        if session.measured_at and reading.at < session.measured_at:
            continue
        session.measured_at = reading.at
        if reading.energy_wh is not None:
            session.meter_wh = reading.energy_wh
        if reading.power_w is not None:
            session.power_w = reading.power_w
        if reading.soc is not None:
            session.soc = reading.soc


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
