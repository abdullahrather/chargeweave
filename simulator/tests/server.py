"""A server that knows only the shape of OCPP messages, so it can't share the library's mistakes."""

import asyncio
import base64
import contextlib
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

from websockets import Subprotocol
from websockets.asyncio.server import ServerConnection, serve

ANSWERS: dict[str, dict[str, Any]] = {
    "BootNotification": {
        "currentTime": "2027-01-01T10:00:00Z",
        "interval": 300,
        "status": "Accepted",
    },
    "Heartbeat": {"currentTime": "2027-01-01T10:00:00Z"},
    "StatusNotification": {},
    "MeterValues": {},
    "TransactionEvent": {},
    "StartTransaction": {"transactionId": 7, "idTagInfo": {"status": "Accepted"}},
    "StopTransaction": {},
    "ReservationStatusUpdate": {},
    "FirmwareStatusNotification": {},
}


class Server:
    def __init__(self, protocol: str) -> None:
        self.protocol = protocol
        self.address = ""
        self.sign_ins: list[tuple[str, str]] = []
        self.messages: list[tuple[str, dict[str, Any]]] = []
        # The last one is given again and again. None breaks the connection, a text is an error.
        self.answers: dict[str, list[dict[str, Any] | str | None]] = {
            action: [answer] for action, answer in ANSWERS.items()
        }
        info = "idTagInfo" if protocol == "ocpp1.6" else "idTokenInfo"
        self.answers["Authorize"] = [{info: {"status": "Accepted"}}]
        self.connection: ServerConnection | None = None
        self._news = asyncio.Condition()
        self._told: dict[str, asyncio.Future[Any]] = {}

    async def _talk(self, connection: ServerConnection) -> None:
        assert connection.request
        credentials = connection.request.headers["Authorization"].removeprefix("Basic ")
        self.sign_ins.append((connection.request.path, base64.b64decode(credentials).decode()))
        self.connection = connection
        async for text in connection:
            kind, unique_id, *rest = json.loads(text)
            if kind != 2:  # an answer, or the code of an error
                self._told[unique_id].set_result(rest[0])
                continue
            action, payload = rest
            answers = self.answers[action]
            answer = answers.pop(0) if len(answers) > 1 else answers[0]
            if answer is None:
                await connection.close()
                return
            await connection.send(
                json.dumps(
                    [4, unique_id, answer, "", {}]
                    if isinstance(answer, str)
                    else [3, unique_id, answer]
                )
            )
            async with self._news:
                self.messages.append((action, payload))
                self._news.notify_all()

    async def tell(self, action: str, **payload: Any) -> Any:
        assert self.connection
        unique_id = f"server-{len(self._told)}"
        self._told[unique_id] = asyncio.get_running_loop().create_future()
        await self.connection.send(json.dumps([2, unique_id, action, payload]))
        async with asyncio.timeout(5):
            return await self._told[unique_id]

    async def heard(
        self, action: str, matches: Callable[[dict[str, Any]], bool] = lambda _: True
    ) -> dict[str, Any]:
        """The first message of the kind, also one that came before. It isn't found again."""
        async with asyncio.timeout(5), self._news:
            while True:
                for index, (kind, payload) in enumerate(self.messages):
                    if kind == action and matches(payload):
                        del self.messages[index]
                        return payload
                await self._news.wait()


@contextlib.asynccontextmanager
async def running(protocol: str) -> AsyncIterator[Server]:
    server = Server(protocol)
    async with serve(
        server._talk, "127.0.0.1", 0, subprotocols=[Subprotocol(protocol)]
    ) as listening:
        port = next(iter(listening.sockets)).getsockname()[1]
        server.address = f"ws://127.0.0.1:{port}/ocpp/org"
        yield server
