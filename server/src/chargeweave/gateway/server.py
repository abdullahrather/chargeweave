"""The WebSocket server: lets charging stations in, and keeps their connections."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from http import HTTPStatus
from typing import Any
from urllib.parse import unquote
from uuid import UUID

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

from chargeweave.config import Settings
from chargeweave.database import UNREACHABLE, Sessions, connect
from chargeweave.gateway.dispatch import Dispatcher
from chargeweave.gateway.link import NewLink
from chargeweave.gateway.station import ConnectedStation, ConnectionEndedError, sign_in
from chargeweave.gateway.v16 import Link16
from chargeweave.gateway.v201 import Link201
from chargeweave.tenancy import check_isolation

log = logging.getLogger(__name__)

# Newest first: a station that speaks both uses it.
VERSIONS: dict[Subprotocol, tuple[str, NewLink]] = {
    Subprotocol("ocpp2.0.1"): ("2.0.1", Link201),
    Subprotocol("ocpp1.6"): ("1.6", Link16),
}


class Charger(ServerConnection):
    """A connection with the station that signed in on it."""

    station: ConnectedStation


@contextlib.asynccontextmanager
async def gateway(settings: Settings, host: str, port: int) -> AsyncIterator[Server]:
    engine = connect(str(settings.database_url))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        await check_isolation(engine)
        dispatcher = Dispatcher(sessions)
        ready = asyncio.Event()
        listening = asyncio.create_task(dispatcher.listen(str(settings.database_url), ready))
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(5):
                await ready.wait()

        async def let_in(connection: ServerConnection, request: Request) -> Response | None:
            assert isinstance(connection, Charger)  # noqa: S101  # what create_connection makes
            return await _let_in(sessions, connection, request)

        async def talk(connection: ServerConnection) -> None:
            assert isinstance(connection, Charger)  # noqa: S101
            await _talk(dispatcher, connection)

        async with serve(
            talk,
            host,
            port,
            create_connection=Charger,
            process_request=let_in,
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
        # The connections are closed now, so nothing waits for a station any more.
        await dispatcher.finish()
    finally:
        await engine.dispose()


async def _let_in(sessions: Sessions, connection: Charger, request: Request) -> Response | None:
    if request.path == "/healthz":
        return connection.respond(HTTPStatus.OK, "ok\n")
    try:
        _, start, organisation, identity = request.path.partition("?")[0].split("/")
        organisation_id, identity = UUID(organisation), unquote(identity)
    except ValueError:
        start = ""
    if start != "ocpp":
        return connection.respond(HTTPStatus.NOT_FOUND, "Not found\n")

    credentials = _credentials(request.headers)
    station = None
    if credentials and credentials[0] == identity:
        try:
            station = await sign_in(sessions, organisation_id, identity, credentials[1])
        except UNREACHABLE:
            log.exception("database unreachable, a station has to wait")
            return connection.respond(HTTPStatus.SERVICE_UNAVAILABLE, "Try again later\n")
    if station is None:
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


async def _talk(dispatcher: Dispatcher, connection: Charger) -> None:
    assert connection.subprotocol  # noqa: S101  # without one there is no connection
    version, new_link = VERSIONS[connection.subprotocol]
    station = connection.station
    link = new_link(station, connection)
    try:
        await station.connected(version)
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
        dispatcher.disconnected(link)
        with contextlib.suppress(*UNREACHABLE):
            await station.disconnected()


def port_of(server: Server) -> int:
    address: Any = next(iter(server.sockets)).getsockname()
    return int(address[1])
