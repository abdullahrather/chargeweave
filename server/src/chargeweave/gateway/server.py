"""The WebSocket server: lets charging stations in, and keeps their connections."""

import asyncio
import contextlib
import logging
import math
import time
from collections.abc import AsyncIterator
from http import HTTPStatus
from typing import Any
from urllib.parse import unquote
from uuid import UUID, uuid7

from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import async_sessionmaker
from websockets import (
    ConnectionClosed,
    Headers,
    InvalidHeader,
    Request,
    Response,
    Subprotocol,
)
from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.headers import parse_authorization_basic

from chargeweave import watching
from chargeweave.config import Settings
from chargeweave.database import UNREACHABLE, Sessions, connect
from chargeweave.gateway.dispatch import Dispatcher
from chargeweave.gateway.journal import Journal
from chargeweave.gateway.link import NewLink
from chargeweave.gateway.station import ConnectedStation, ConnectionEndedError, sign_in
from chargeweave.gateway.v16 import Link16
from chargeweave.gateway.v21 import Link21
from chargeweave.gateway.v201 import Link201
from chargeweave.gateways import give_sign, give_signs, say_goodbye
from chargeweave.roaming.handshake import Roaming, make_roaming
from chargeweave.roaming.outside import Ask
from chargeweave.tenancy import check_isolation

log = logging.getLogger(__name__)

# Newest first: a station that speaks several uses it.
VERSIONS: dict[Subprotocol, tuple[str, NewLink]] = {
    Subprotocol("ocpp2.1"): ("2.1", Link21),
    Subprotocol("ocpp2.0.1"): ("2.0.1", Link201),
    Subprotocol("ocpp1.6"): ("1.6", Link16),
}


class Charger(ServerConnection):
    """A connection with the station that signed in on it."""

    station: ConnectedStation


class Arrivals:
    """Stations that are connecting, up to the answer to their first message.

    That is much more work than what comes later. When thousands connect at once, as after a power
    cut, the first ones get through and the others are asked to try again. If all were let in, they
    would all wait too long for their answers, give up and start over.
    """

    MOST = 100
    SECONDS = 30.0
    # Whoever was refused is expected back within this time.
    BACK_WITHIN = 10

    def __init__(self) -> None:
        self._connections: set[ServerConnection] = set()
        self._refused_at = -math.inf

    def admit(self, connection: ServerConnection) -> bool:
        if len(self._connections) >= self.MOST:
            self._refused_at = time.monotonic()
            return False
        self._connections.add(connection)
        # Whoever says nothing doesn't keep the others out.
        asyncio.get_running_loop().call_later(self.SECONDS, self.settled, connection)
        return True

    def crowded(self) -> bool:
        """Whether more stations want to connect than can."""
        return time.monotonic() - self._refused_at < self.BACK_WITHIN

    def settled(self, connection: ServerConnection) -> None:
        self._connections.discard(connection)


@contextlib.asynccontextmanager
async def gateway(
    settings: Settings, host: str, port: int, ask: Ask | None = None
) -> AsyncIterator[Server]:
    # Without the check: when the database was restarted, the stations send their messages again.
    engine = connect(str(settings.database_url), check=False)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    roaming = make_roaming(settings, sessions, ask)
    # With a connection of its own, the sign of life doesn't wait behind thousands of reports. If
    # it did, a busy gateway would count as gone, and all its stations would have to come again.
    signs_engine = connect(str(settings.database_url))
    signs = async_sessionmaker(signs_engine)
    try:
        await check_isolation(engine)
        gateway_id = uuid7()
        await give_sign(signs, gateway_id)
        journal = Journal(engine)
        arrivals = Arrivals()
        key = settings.secrets_key.get_secret_value()
        vault = Fernet(key) if key else None
        dispatcher = Dispatcher(sessions, arrivals.crowded, vault)
        ready = asyncio.Event()
        listening = asyncio.create_task(dispatcher.listen(str(settings.database_url), ready))
        announcing = asyncio.create_task(dispatcher.announce())
        looking = asyncio.create_task(dispatcher.look_at_settings())
        signing = asyncio.create_task(give_signs(signs, gateway_id))
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(5):
                await ready.wait()

        async def let_in(connection: ServerConnection, request: Request) -> Response | None:
            assert isinstance(connection, Charger)  # noqa: S101  # what create_connection makes
            return await _let_in(sessions, journal, roaming, arrivals, connection, request)

        def answered(connection: ServerConnection, _: Request, response: Response) -> None:
            # Whoever doesn't get in, for whatever reason, leaves the place to others.
            if response.status_code != HTTPStatus.SWITCHING_PROTOCOLS:
                arrivals.settled(connection)

        async def talk(connection: ServerConnection) -> None:
            assert isinstance(connection, Charger)  # noqa: S101
            await _talk(gateway_id, dispatcher, arrivals, connection)

        async with serve(
            talk,
            host,
            port,
            create_connection=Charger,
            process_request=let_in,
            process_response=answered,
            subprotocols=list(VERSIONS),
            # Its buffers take more memory per connection than the short messages save.
            compression=None,
            max_size=256 * 1024,
            # Finds connections that broke without a word, as mobile networks do.
            ping_interval=60,
            ping_timeout=30,
        ) as server:
            yield server
        listening.cancel()
        announcing.cancel()
        looking.cancel()
        # The connections are closed now, so nothing waits for a station any more.
        await dispatcher.finish()
        signing.cancel()
        with contextlib.suppress(*UNREACHABLE):
            await say_goodbye(signs, gateway_id)
    finally:
        await engine.dispose()
        await signs_engine.dispose()


async def _let_in(
    sessions: Sessions,
    journal: Journal,
    roaming: Roaming | None,
    arrivals: Arrivals,
    connection: Charger,
    request: Request,
) -> Response | None:
    if request.path == "/healthz":
        return connection.respond(HTTPStatus.OK, "ok\n")
    try:
        _, start, organisation, identity = request.path.partition("?")[0].split("/")
        organisation_id, identity = UUID(organisation), unquote(identity)
    except ValueError:
        start = ""
    if start != "ocpp":
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found\n")

    if not arrivals.admit(connection):
        response = connection.respond(HTTPStatus.SERVICE_UNAVAILABLE, "Try again later\n")
        watching.refused.add(1, {"reason": "crowded"})
        response.headers["Retry-After"] = str(arrivals.BACK_WITHIN)
        return response
    credentials = _credentials(request.headers)
    station = None
    # PostgreSQL can't even look for a zero byte.
    if credentials and credentials[0] == identity and "\0" not in identity:
        try:
            station = await sign_in(
                sessions, journal, roaming, organisation_id, identity, credentials[1]
            )
        except UNREACHABLE:
            log.exception("database unreachable, a station has to wait")
            return connection.respond(HTTPStatus.SERVICE_UNAVAILABLE, "Try again later\n")
    if station is None:
        watching.refused.add(1, {"reason": "unknown"})
        # The same answer whether the station exists or not.
        log.warning("a station was refused: organisation %s", organisation_id)
        response = connection.respond(HTTPStatus.UNAUTHORIZED, "Unknown station or password\n")
        response.headers["WWW-Authenticate"] = 'Basic realm="Chargeweave"'
        return response
    connection.station = station
    return None


def _credentials(headers: Headers) -> tuple[str, str] | None:
    try:
        return parse_authorization_basic(headers["Authorization"])
    except KeyError, InvalidHeader:  # KeyError also for several of them
        return None


async def _talk(
    gateway_id: UUID, dispatcher: Dispatcher, arrivals: Arrivals, connection: Charger
) -> None:
    assert connection.subprotocol  # noqa: S101  # without one there is no connection
    version, new_link = VERSIONS[connection.subprotocol]
    station = connection.station
    link = new_link(station, connection)

    def first_settled() -> None:
        link.settled = lambda: None
        arrivals.settled(connection)
        dispatcher.ready(link)

    link.settled = first_settled
    watching.connected.add(1)
    try:
        await station.connected(gateway_id, version)
        log.info("station %s connected, OCPP %s", station.id, version)
        dispatcher.connected(link)
        await link.start()
    except ConnectionClosed:
        log.info("station %s disconnected", station.id)
    except ConnectionEndedError:
        log.info("station %s has to sign in again", station.id)
        await connection.close(1008, "sign in again")
    except UNREACHABLE:
        # Nothing was answered, so the station sends it again once it is back.
        log.exception("database unreachable, station %s has to reconnect", station.id)
        await connection.close(1013, "try again later")
    finally:
        watching.connected.add(-1)
        arrivals.settled(connection)
        dispatcher.disconnected(link)
        with contextlib.suppress(*UNREACHABLE):
            await station.disconnected()
        dispatcher.changed(link)


def port_of(server: Server) -> int:
    address: Any = next(iter(server.sockets)).getsockname()
    return int(address[1])
