"""What both versions of OCPP share: every message is saved before it is dealt with."""

import asyncio
import json
import logging
from abc import abstractmethod
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from ocpp.charge_point import ChargePoint
from ocpp.exceptions import OCPPError
from websockets.asyncio.server import ServerConnection

from chargeweave.commands import ANSWER_SECONDS, Command
from chargeweave.gateway.station import ConnectedStation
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
        # Called when a message has been dealt with.
        self.settled: Callable[[], None] = lambda: None
        # Called when that may have changed what is known of the station.
        self.changed: Callable[[], None] = lambda: None
        self.sending_cards = asyncio.Lock()

    async def route_message(self, raw_msg: str | bytes) -> None:
        message = raw_msg if isinstance(raw_msg, str) else raw_msg.decode(errors="replace")
        heartbeat = _heartbeat_id(message)
        # Heartbeats say nothing but "I'm here", and would be most of what is saved.
        await self.station.received(None if heartbeat else message)
        self._heartbeat_answer = f"[3,{heartbeat}," if heartbeat else None
        await super().route_message(message)
        self.settled()
        if not heartbeat:
            self.changed()

    @abstractmethod
    async def command(self, command_id: UUID, command: Command) -> str:
        """Tells the station to do something, and returns its answer."""

    @abstractmethod
    async def stop(self, transaction_id: str) -> str:
        """Tells the station to stop charging."""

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


type NewLink = Callable[[ConnectedStation, ServerConnection], Link]


def now() -> str:
    return format_time(datetime.now(UTC))


def format_time(at: datetime) -> str:
    return at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def items_at_once(value: object) -> int:
    """How many cards a station takes in one message, from its own setting."""
    try:
        return min(max(int(str(value)), 1), MOST_CARDS)
    except ValueError:
        return FEW_CARDS


def _heartbeat_id(message: str) -> str | None:
    """The id of a heartbeat, as it is written in the message; None for other messages."""
    try:
        match json.loads(message):
            case [2, str(unique_id), "Heartbeat", *_]:
                return json.dumps(unique_id)
    except ValueError, RecursionError:
        pass
    return None
