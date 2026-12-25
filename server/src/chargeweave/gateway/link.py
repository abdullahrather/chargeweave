"""What both versions of OCPP share: every message is saved before it is dealt with."""

import asyncio
import json
import logging
import time
from abc import abstractmethod
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from ocpp.charge_point import ChargePoint
from ocpp.exceptions import OCPPError
from websockets.asyncio.server import ServerConnection

from chargeweave import watching
from chargeweave.commands import ANSWER_SECONDS, Command, UpdateFirmware
from chargeweave.gateway.station import ConnectedStation
from chargeweave.limits import Kind, Limit
from chargeweave.models import Card


def _without_contents(record: logging.LogRecord) -> bool:
    """Messages can hold card numbers, and the library writes whole messages into the log."""
    record.msg = f"message from a station: {str(record.msg).partition('%')[0].strip()}"
    record.args = ()
    if record.exc_info and isinstance(record.exc_info[1], OCPPError):
        record.msg += f" {type(record.exc_info[1]).__name__}"
        record.exc_info = None
    return record.levelno > logging.DEBUG


_library_log = logging.getLogger("chargeweave.gateway.ocpp")
_library_log.addFilter(_without_contents)


# Between a phase and neutral.
VOLTS = 230

# So many settings are asked for in one message. Stations may refuse longer ones.
SETTINGS_AT_ONCE = 10

# In one message, however many the station would take, and where it doesn't say.
MOST_CARDS, FEW_CARDS = 200, 20


class Link(ChargePoint):
    def __init__(self, station: ConnectedStation, connection: ServerConnection) -> None:
        super().__init__(
            str(station.id), connection, response_timeout=ANSWER_SECONDS, logger=_library_log
        )
        self.station = station
        self._socket = connection
        # The start of the answer to the last heartbeat.
        self._heartbeat_answer: str | None = None
        # Whether the station takes limits in watts only, once it was asked.
        self._in_watts: bool | None = None
        # Called when a message has been dealt with.
        self.settled: Callable[[], None] = lambda: None
        # Called when that may have changed what is known of the station.
        self.changed: Callable[[], None] = lambda: None
        self.sending_cards = asyncio.Lock()
        self.sending_limits = asyncio.Lock()
        self.reading_settings = asyncio.Lock()
        # When the settings were last asked for, by the clock that never jumps.
        self.settings_asked_at = float("-inf")
        self.looking_at_certificates = asyncio.Lock()
        self.sending_certificate = asyncio.Lock()
        self.certificates_looked_at = float("-inf")
        # Whether a certificate would be signed for the station, and signing what it has asked for.
        self.may_certify: Callable[[], Awaitable[bool]] = _never
        self.certify: Callable[[str], Awaitable[None]] = _nothing

    async def route_message(self, raw_msg: str | bytes) -> None:
        message = raw_msg if isinstance(raw_msg, str) else raw_msg.decode(errors="replace")
        unique_id, action = _call(message)
        # A station may write anything there, and each new name would be measured apart.
        known = "answer" if action is None else action if action in self.route_map else "unknown"
        began = time.perf_counter()
        with watching.span(known) as span:
            span.set_attribute("station.id", str(self.station.id))
            await self._handle(message, unique_id if action == "Heartbeat" else None)
        watching.message_seconds.record(
            time.perf_counter() - began, {"action": known, "version": self._ocpp_version}
        )

    async def _handle(self, message: str, heartbeat: str | None) -> None:
        # Heartbeats say nothing but "I'm here", and would be most of what is saved.
        await self.station.received(None if heartbeat else message)
        self._heartbeat_answer = f"[3,{heartbeat}," if heartbeat else None
        await super().route_message(message)
        self.settled()
        if not heartbeat:
            self.changed()

    @abstractmethod
    async def command(self, command_id: UUID, command: Command | UpdateFirmware) -> str:
        """Tells the station to do something, and returns its answer."""

    @abstractmethod
    async def stop(self, transaction_id: str) -> str:
        """Tells the station to stop charging."""

    @abstractmethod
    async def reserve(self, number: int, evse: int, card: Card, until: datetime) -> str:
        """Tells the station to keep a charging point for a card."""

    @abstractmethod
    async def cancel_reservation(self, number: int) -> str:
        """Tells the station to let everyone charge there again."""

    @abstractmethod
    async def prepare_card_list(self) -> int | None:
        """Makes the station use its own list of cards. Returns how many it takes at once, or None
        if it can't keep any."""

    @abstractmethod
    def listable(self, cards: Sequence[Card]) -> Sequence[Card]:
        """The cards that fit into the station's list."""

    @abstractmethod
    async def send_cards(self, number: int, cards: Sequence[Card], *, first: bool) -> str:
        """Sends a part of the list. The first one replaces the list before."""

    @abstractmethod
    async def set_limit(self, limit: Limit, phases: int) -> str:
        """Sets the most that a charging point may take, with and without a car there, also for
        the car that is charging. It replaces the one of the same kind before."""

    @abstractmethod
    async def clear_limit(self, evse: int, kind: Kind) -> str:
        """Takes a limit away."""

    # Plug and Charge needs OCPP 2.0.1.
    takes_certificates = False

    async def installed_certificates(self) -> set[str]:
        """The serial numbers of the roots for ISO 15118 that it has, and of its own
        certificates."""
        raise NotImplementedError

    async def install_root(self, certificate: str, *, of_contracts: bool) -> str:
        """Gives it a V2G root, or the one that the contracts of cars lead up to."""
        raise NotImplementedError

    async def have_it_ask(self) -> str:
        """Has it ask for a certificate for ISO 15118."""
        raise NotImplementedError

    async def bring_certificate(self, chain: str) -> str:
        """Gives it the certificate that it has asked for."""
        raise NotImplementedError

    async def give_back(self, evse: int, transaction_id: str, watts: int, until: datetime) -> str:
        """Has the car give so much back until then. Only from OCPP 2.1 on."""
        return "NotSupported"

    async def stop_giving(self, evse: int) -> str:
        return "Unknown"

    @abstractmethod
    async def read_settings(self, names: Sequence[str]) -> dict[str, str | None]:
        """What the settings are now. Those that the station doesn't have are missing."""

    @abstractmethod
    async def change_setting(self, name: str, value: str) -> str:
        """Changes a setting, and returns the station's answer."""

    async def _limit(self, amps: int, phases: int) -> tuple[bool, int]:
        """Whether the station wants the limit in watts, and the limit."""
        if self._in_watts is None:
            # Most take amps. Fast chargers with direct current may take watts only.
            units = (await self._limit_units() or "").lower()
            self._in_watts = ("w" in units.split(",") or "power" in units) and not (
                "a" in units.split(",") or "current" in units
            )
        return (True, amps * VOLTS * phases) if self._in_watts else (False, amps)

    @abstractmethod
    async def _limit_units(self) -> str | None:
        """The units that the station takes limits in, as it says it."""

    async def _ask(self, request: Any) -> str:
        return str((await self._request(request)).status)

    async def _request(self, request: Any) -> Any:
        asking = asyncio.create_task(self.call(request, suppress=False))
        gone = asyncio.create_task(self._socket.wait_closed())
        await asyncio.wait({asking, gone}, return_when=asyncio.FIRST_COMPLETED)
        gone.cancel()
        if not asking.done():
            asking.cancel()
            raise TimeoutError("the station disconnected before it answered")
        return await asking

    async def _send(self, message: Any) -> None:
        if not (self._heartbeat_answer and message.startswith(self._heartbeat_answer)):
            await self.station.sent(message)
        await super()._send(message)


async def _never() -> bool:
    return False


async def _nothing(_: str) -> None:
    """Nobody signs anything."""


type NewLink = Callable[[ConnectedStation, ServerConnection], Link]


def now() -> str:
    return format_time(datetime.now(UTC))


def format_time(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# While both are good, the one with the higher level counts.
LEVELS: dict[Kind, int] = {"fallback": 0, "now": 1}


def limit_id(evse: int, kind: Kind) -> int:
    return evse * len(LEVELS) + LEVELS[kind]


def limit_start() -> str:
    """Limits count at once, also if the station's clock is slow."""
    return format_time(datetime.now(UTC) - timedelta(hours=1))


def items_at_once(value: object) -> int:
    """How many cards a station takes in one message, from its own setting."""
    try:
        return min(max(int(str(value)), 1), MOST_CARDS)
    except ValueError:
        return FEW_CARDS


def _call(message: str) -> tuple[str, str] | tuple[None, None]:
    """The id of what a station asks, as it is written in the message, and what it asks for."""
    try:
        match json.loads(message):
            case [2, str(unique_id), str(action), *_]:
                return json.dumps(unique_id), action
    except ValueError, RecursionError:
        pass
    return None, None
