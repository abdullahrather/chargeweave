"""What both versions of OCPP share: every message is saved before it is dealt with."""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from ocpp.charge_point import ChargePoint
from websockets.asyncio.server import ServerConnection

from chargeweave.gateway.station import ConnectedStation

log = logging.getLogger(__name__)


class Link(ChargePoint):
    def __init__(self, station: ConnectedStation, connection: ServerConnection) -> None:
        super().__init__(str(station.id), connection, logger=log)
        self.station = station
        # The start of the answer to the last heartbeat.
        self._heartbeat_answer: str | None = None

    async def route_message(self, raw_msg: str | bytes) -> None:
        message = raw_msg if isinstance(raw_msg, str) else raw_msg.decode(errors="replace")
        heartbeat = _heartbeat_id(message)
        # Heartbeats say nothing but "I'm here", and would be most of what is saved.
        await self.station.received(None if heartbeat else message)
        self._heartbeat_answer = f"[3,{heartbeat}," if heartbeat else None
        await super().route_message(message)

    async def _send(self, message: Any) -> None:
        if not (self._heartbeat_answer and message.startswith(self._heartbeat_answer)):
            await self.station.sent(message)
        await super()._send(message)


type NewLink = Callable[[ConnectedStation, ServerConnection], Link]


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _heartbeat_id(message: str) -> str | None:
    """The id of a heartbeat, as it is written in the message; None for other messages."""
    try:
        match json.loads(message):
            case [2, str(unique_id), "Heartbeat", *_]:
                return json.dumps(unique_id)
    except ValueError, RecursionError:
        pass
    return None
