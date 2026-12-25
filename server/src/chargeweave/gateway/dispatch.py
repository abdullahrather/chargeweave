"""Passes commands, limits and changed cards on to the stations that are connected here."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from functools import partial
from uuid import UUID

from cryptography.fernet import Fernet
from ocpp.exceptions import NotImplementedError as NotImplementedCallError
from ocpp.exceptions import NotSupportedError, OCPPError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from websockets import ConnectionClosed

from chargeweave.background import Background
from chargeweave.cards import CHANNEL as CARDS
from chargeweave.changes import Announcer
from chargeweave.commands import (
    CHANNEL,
    COMMAND,
    LIFETIME,
    AnyCommand,
    CancelReservation,
    CommandStatus,
    Reserve,
    StopCharging,
)
from chargeweave.configuration import CHANNEL as SETTINGS
from chargeweave.database import Sessions
from chargeweave.gateway.card_lists import CardLists
from chargeweave.gateway.certificate_keeper import CertificateKeeper
from chargeweave.gateway.limits import LimitSender
from chargeweave.gateway.link import Link
from chargeweave.gateway.returns import ReturnSender
from chargeweave.gateway.station_settings import SettingsKeeper
from chargeweave.limits import CHANNEL as LIMITS
from chargeweave.models import Card, ChargingSession, Reservation, Station, StationCommand
from chargeweave.notifications import listen
from chargeweave.plug_and_charge import CHANNEL as CERTIFICATES
from chargeweave.tenancy import enter

log = logging.getLogger(__name__)

STATUSES: dict[str, CommandStatus] = {
    "Accepted": "accepted",
    "Unlocked": "accepted",
    # Instead of an update that it was asked for before.
    "AcceptedCanceled": "accepted",
    "Scheduled": "scheduled",
    "NotSupported": "not_supported",
}


class Dispatcher:
    def __init__(
        self, sessions: Sessions, crowded: Callable[[], bool], vault: Fernet | None = None
    ) -> None:
        self._sessions = sessions
        self._links: dict[UUID, Link] = {}
        self._background = Background()
        self._card_lists = CardLists(sessions, crowded)
        self._limits = LimitSender(sessions)
        self._returns = ReturnSender(sessions)
        self._settings = SettingsKeeper(sessions, crowded)
        self._certificates = CertificateKeeper(sessions, vault)
        self._announcer = Announcer(sessions)

    def connected(self, link: Link) -> None:
        self._links[link.station.id] = link
        link.changed = lambda: self.changed(link)
        link.may_certify = lambda: self._certificates.wants(link)
        link.certify = lambda request: self._certify(link, request)
        link.station.power_changed = True
        self.changed(link)

    def changed(self, link: Link) -> None:
        """Something happened at the station that people may be looking at."""
        station = link.station
        power, station.power_changed = station.power_changed, False
        self._announcer.changed(station.organisation_id, station.id, power=power)

    async def announce(self) -> None:
        """Tells open pages what has changed, until it is cancelled."""
        await self._announcer.run()

    def disconnected(self, link: Link) -> None:
        # A newer connection of the station may have taken its place.
        if self._links.get(link.station.id) is link:
            del self._links[link.station.id]

    def ready(self, link: Link) -> None:
        """The station has been answered, so it listens too."""
        # It may have forgotten its limits while it was away.
        self._background.run("sending limits", self._send_limits(link, again=True))
        self._background.run("sending cards", self._send_cards(link))
        # It may have lost its settings, for example with an update or a repair.
        self._background.run("reading settings", self._read_settings(link, restarted=True))
        self._background.run("looking at certificates", self._look_at_certificates(link))

    async def look_at_settings(self) -> None:
        """Has the stations asked for their settings from time to time, until it is cancelled."""
        while True:
            await asyncio.sleep(60)
            for link in self._links.values():
                if self._settings.is_time(link):
                    self._background.run("reading settings", self._read_settings(link))
                if self._certificates.is_time(link):
                    self._background.run(
                        "looking at certificates", self._look_at_certificates(link)
                    )

    async def _look_at_certificates(self, link: Link) -> None:
        if await self._certificates.look(link):
            self.changed(link)

    async def _certify(self, link: Link, request: str) -> None:
        self._background.run("signing a certificate", self._sign(link, request))

    async def _sign(self, link: Link, request: str) -> None:
        await self._certificates.certify(link, request)
        self.changed(link)

    async def _read_settings(self, link: Link, *, restarted: bool = False) -> None:
        if await self._settings.look(link, restarted=restarted):
            self.changed(link)

    async def _send_cards(self, link: Link) -> None:
        await self._card_lists.bring_up_to_date(link)
        self.changed(link)

    async def _send_limits(self, link: Link, *, again: bool = False) -> None:
        limits = await self._limits.send(link, again=again)
        # Afterwards, because what a car takes loads the circuits more.
        if await self._returns.send(link, again=again) or limits:
            self.changed(link)

    async def finish(self) -> None:
        """Waits until every command that was sent has a result."""
        await self._background.finish()

    async def listen(self, database_url: str, ready: asyncio.Event) -> None:
        """Waits for commands until it is cancelled."""
        channels = {
            CHANNEL: self._hear,
            CARDS: self._hear_of_cards,
            LIMITS: self._hear_of_limits,
            SETTINGS: self._hear_of_settings,
            CERTIFICATES: self._hear_of_certificates,
        }
        await listen(database_url, channels, ready)

    def _hear(self, payload: str) -> None:
        organisation_id, station_id, command_id = (UUID(part) for part in payload.split())
        if link := self._links.get(station_id):
            self._background.run("a command", self._pass_on(link, organisation_id, command_id))

    def _hear_of_cards(self, payload: str) -> None:
        organisation_id = UUID(payload)
        for link in self._links.values():
            if link.station.organisation_id == organisation_id:
                self._background.run("sending cards", self._send_cards(link))

    def _hear_of_limits(self, payload: str) -> None:
        if link := self._links.get(UUID(payload)):
            self._background.run("sending limits", self._send_limits(link))

    def _hear_of_certificates(self, payload: str) -> None:
        for link in self._links.values():
            if link.station.organisation_id == UUID(payload):
                self._background.run("looking at certificates", self._look_at_certificates(link))

    def _hear_of_settings(self, payload: str) -> None:
        organisation_id, *station = (UUID(part) for part in payload.split())
        for link in self._links.values():
            if link.station.organisation_id == organisation_id and station in (
                [],
                [link.station.id],
            ):
                self._background.run("reading settings", self._read_settings(link))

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
                    # The station may have a newer connection, here or at another gateway.
                    select(Station.id)
                    .where(
                        Station.id == link.station.id,
                        Station.connection_id == link.station.connection_id,
                    )
                    .exists(),
                )
                .values(status="sent")
                .returning(StationCommand.command)
            )
            if stored is None:
                return
            command = COMMAND.validate_python(stored)
            tell = await _what_to_tell(db, link, command_id, command)

        status: CommandStatus
        try:
            answer = await tell()
            status = STATUSES.get(answer, "rejected")
            if isinstance(command, CancelReservation) and answer == "Rejected":
                status = "accepted"  # it doesn't know it any more, so it keeps nothing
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
            if isinstance(command, CancelReservation) and status == "accepted":
                await db.execute(
                    update(Reservation)
                    .where(Reservation.id == command.reservation_id, Reservation.ended_at.is_(None))
                    .values(ended_at=func.now())
                )
        self.changed(link)


async def _what_to_tell(
    db: AsyncSession, link: Link, command_id: UUID, command: AnyCommand
) -> Callable[[], Awaitable[str]]:
    """The message for a command. Some need to know what the station calls things."""
    match command:
        case StopCharging():
            id = command.session_id
            query = select(ChargingSession.transaction_id).where(ChargingSession.id == id)
            return partial(link.stop, (await db.scalars(query)).one())
        case Reserve():
            number, card = (
                await db.execute(
                    select(Reservation.number, Card.number)
                    .join(Card, Card.id == Reservation.card_id)
                    .where(Reservation.id == command_id)
                )
            ).one()
            return partial(link.reserve, number, command.evse, card, command.until)
        case CancelReservation():
            query_number = select(Reservation.number).where(
                Reservation.id == command.reservation_id
            )
            return partial(link.cancel_reservation, (await db.scalars(query_number)).one())
        case _:
            return partial(link.command, command_id, command)
