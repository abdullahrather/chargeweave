"""A connected charging station in the database."""

import contextlib
import hmac
import logging
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import case, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import plan_soon
from chargeweave.commands import firmware_number
from chargeweave.database import Sessions
from chargeweave.gateway.contracts import CertificateState, Proof, state_of
from chargeweave.gateway.events import (
    OCCUPIED,
    Booted,
    CanReturn,
    ConnectorStatus,
    Event,
    FirmwareNews,
    ReservationEnded,
    SessionReport,
    StationStatus,
    Status,
)
from chargeweave.gateway.journal import Entry, Journal
from chargeweave.gateway.permission import Permission, everybody_may, permission
from chargeweave.gateway.recorder import Recorder
from chargeweave.gateway.visitors import Visitors
from chargeweave.models import (
    Card,
    ChargingSession,
    Connector,
    FirmwareCampaign,
    FirmwareUpdate,
    Station,
    Vehicle,
)
from chargeweave.roaming.handshake import Roaming
from chargeweave.security import hash_token
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)


class ConnectionEndedError(Exception):
    """The station was deleted, got a new password, or has connected again in the meantime."""


class ConnectedStation:
    def __init__(
        self,
        sessions: Sessions,
        journal: Journal,
        roaming: Roaming | None,
        organisation_id: UUID,
        station_id: UUID,
    ) -> None:
        self._sessions = sessions
        self._journal = journal
        self.organisation_id = organisation_id
        self.id = station_id
        self.connection_id = uuid7()
        self._visitors = Visitors(self._begin, roaming, organisation_id, station_id)
        # The number of the next session in OCPP 1.6, if it was given out before.
        self.next_number: int | None = None
        # Whether something happened that matters for sharing power, until it is announced.
        self.power_changed = False
        # What each car was last said to be doing.
        self._doing: dict[str, Status | None] = {}
        # What a car could give back that said so before its session began, by charging point.
        self._can_return_soon: dict[int, Decimal] = {}

    @contextlib.asynccontextmanager
    async def _begin(self) -> AsyncIterator[AsyncSession]:
        async with self._sessions.begin() as db:
            await enter(db, self.organisation_id)
            yield db

    async def connected(self, gateway_id: UUID, ocpp_version: str) -> None:
        """Takes the station over from an earlier connection, which ends at its next message."""
        async with self._begin() as db:
            await db.execute(
                update(Station)
                .where(Station.id == self.id)
                .values(
                    connection_id=self.connection_id,
                    gateway_id=gateway_id,
                    last_seen_at=func.now(),
                    ocpp_version=ocpp_version,
                )
            )

    async def disconnected(self) -> None:
        self.power_changed = True
        async with self._begin() as db:
            await db.execute(
                update(Station)
                .where(Station.id == self.id, Station.connection_id == self.connection_id)
                .values(connection_id=None, gateway_id=None)
            )

    async def received(self, message: str | None) -> None:
        """Notes a sign of life, and saves the message before anything is done with it."""
        await self._save(message, from_station=True)

    async def sent(self, message: str) -> None:
        await self._save(message, from_station=False)

    async def _save(self, message: str | None, *, from_station: bool) -> None:
        entry = Entry(self.organisation_id, self.id, self.connection_id, from_station, message)
        if not await self._journal.save(entry):
            raise ConnectionEndedError

    def _matters_for_power(self, event: Event) -> bool:
        """Most reports are just the next meter reading. Those can wait for the next look."""
        if not isinstance(event, SessionReport):
            return True
        known = event.transaction_id in self._doing
        same = event.status in {None, self._doing.get(event.transaction_id)}
        if event.ended:
            self._doing.pop(event.transaction_id, None)
        elif not (known and same):
            self._doing[event.transaction_id] = event.status
        return event.started or event.ended or not (known and same)

    async def apply(self, event: Event) -> None:
        self.power_changed |= self._matters_for_power(event)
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
                    await self._firmware_works(db, event.firmware_version)
                case StationStatus():
                    same = Station.status == event.status
                    await self._change(
                        db,
                        status=event.status,
                        status_since=case((same, Station.status_since), else_=func.now()),
                        error=event.error,
                    )
                case ConnectorStatus():
                    if event.status == "available":
                        self._can_return_soon.pop(event.evse, None)
                    await self._set_connector(db, event)
                case SessionReport():
                    await self._recorder(db).report(event)
                    if event.started and event.evse in self._can_return_soon:
                        watts = self._can_return_soon.pop(event.evse)
                        await self._can_return(db, CanReturn(event.evse, watts))
                case ReservationEnded():
                    await self._recorder(db).end_reservation(event.number)
                case FirmwareNews():
                    await self._firmware_goes_on(db, event)
                case CanReturn():
                    await self._can_return(db, event)

    async def start_numbered_session(
        self,
        evse: int,
        connector: int,
        at: datetime,
        meter_wh: int,
        card_number: str,
        reservation: int | None = None,
    ) -> int:
        """A session in OCPP 1.6, where the server gives it a number."""
        self.power_changed = True
        async with self._begin() as db:
            return await self._recorder(db).start_numbered(
                evse, connector, at, Decimal(meter_wh), card_number, self.next_number, reservation
            )

    async def contract_state(self, number: str, proof: Proof) -> CertificateState | None:
        async with self._begin() as db:
            return await state_of(db, self.organisation_id, number, proof)

    async def permission(self, card_number: str, *, is_contract: bool = False) -> Permission:
        async with self._begin() as db:
            known = await permission(
                db, self.organisation_id, self.id, card_number, is_contract=is_contract
            )
        if known:
            return known
        # Also where everybody may charge: a partner pays for its drivers.
        visiting = await self._visitors.permission(card_number)
        if visiting and visiting.verdict == "accepted":
            return visiting
        async with self._begin() as db:
            if await everybody_may(db, self.organisation_id):
                return Permission("accepted")
        return visiting or Permission("unknown")

    async def _firmware_works(self, db: AsyncSession, version: str | None) -> None:
        """The station has started. If it is what a campaign wanted, that is done, even if it took
        longer than anybody waited."""
        await db.execute(
            update(FirmwareUpdate)
            .where(
                FirmwareUpdate.station_id == self.id,
                FirmwareUpdate.status.in_(("asked", "downloading", "installing", "failed")),
                FirmwareUpdate.campaign_id == FirmwareCampaign.id,
                FirmwareCampaign.finished_at.is_(None),
                FirmwareCampaign.version == version,
            )
            .values(status="done", failure=None, ended_at=func.now())
            .execution_options(synchronize_session=False)
        )

    async def _firmware_goes_on(self, db: AsyncSession, news: FirmwareNews) -> None:
        going_on = await db.scalar(
            select(FirmwareUpdate)
            .where(
                FirmwareUpdate.station_id == self.id,
                FirmwareUpdate.status.in_(("asked", "downloading", "installing")),
            )
            .with_for_update()
        )
        if going_on is None or going_on.command_id is None:
            return
        if news.number is not None and news.number != firmware_number(going_on.command_id):
            return
        going_on.status, going_on.answer, going_on.failure = news.status, news.answer, news.failure
        if news.failure:
            going_on.ended_at = func.now()

    async def _can_return(self, db: AsyncSession, event: CanReturn) -> None:
        site = select(Station.site_id).where(Station.id == ChargingSession.station_id)
        going_on = await db.scalar(
            update(ChargingSession)
            .where(
                ChargingSession.station_id == self.id,
                ChargingSession.evse == event.evse,
                ChargingSession.ended_at.is_(None),
                ChargingSession.abandoned.is_(False),
            )
            .values(can_return_w=event.watts)
            .returning(site.scalar_subquery())
        )
        if going_on:
            await plan_soon(db, self.organisation_id, going_on)
        else:
            self._can_return_soon[event.evse] = event.watts

    async def may_give_back(self, card_number: str) -> bool:
        """Whether it is the card of a vehicle that may give something back."""
        async with self._begin() as db:
            found = await db.scalar(
                select(Vehicle.keeps_percent)
                .join(Card, Card.vehicle_id == Vehicle.id)
                .where(
                    Card.organisation_id == self.organisation_id,
                    Card.number == card_number.upper(),
                )
            )
        return found is not None

    def _recorder(self, db: AsyncSession) -> Recorder:
        return Recorder(db, self.organisation_id, self.id)

    async def _set_connector(self, db: AsyncSession, event: ConnectorStatus) -> None:
        new = insert(Connector).values(
            organisation_id=self.organisation_id,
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
                    # Some stations repeat themselves. It is as old as when they first said it.
                    "updated_at": case(
                        (Connector.status == new.excluded.status, Connector.updated_at),
                        else_=func.now(),
                    ),
                },
                # "Occupied" says less than what the session has told already.
                where=(new.excluded.status != "occupied") | Connector.status.not_in(OCCUPIED),
            )
        )

    async def _change(self, db: AsyncSession, **values: Any) -> None:
        await db.execute(update(Station).where(Station.id == self.id).values(**values))


async def sign_in(
    sessions: Sessions,
    journal: Journal,
    roaming: Roaming | None,
    organisation_id: UUID,
    identity: str,
    password: str,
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
    return ConnectedStation(sessions, journal, roaming, organisation_id, found.id)
