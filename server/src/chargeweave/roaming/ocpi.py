"""What roaming partners ask this server, as OCPI says it.

It isn't in the API's own description: partners follow OCPI's.
"""

import base64
import binascii
import contextlib
import json
import logging
from collections.abc import Callable, Coroutine
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select

from chargeweave.database import Sessions
from chargeweave.models import Organisation, Partner
from chargeweave.roaming.handshake import Credentials, NoCommonVersion, Roaming
from chargeweave.roaming.outside import PartnerError
from chargeweave.roaming.versions import VERSIONS, spoken, understood
from chargeweave.security import hash_token
from chargeweave.tenancy import enter, record

log = logging.getLogger(__name__)

MOST_BYTES = 1_000_000

PREFIX = "/ocpi"
# Of OCPI, in which the request is that we are answering.
version_now: ContextVar[str] = ContextVar("version_now", default=VERSIONS[-1])


class OcpiError(Exception):
    """OCPI wants HTTP errors only for what isn't there, isn't allowed or isn't JSON. Whatever is
    wrong in a request beyond that is told with 200 and a code of OCPI's."""

    def __init__(self, status: int, code: int, message: str) -> None:
        self.status = status
        self.code = code
        self.message = message


def answer(
    data: Any = None,
    *,
    status: int = 200,
    code: int = 1000,
    message: str = "",
    headers: dict[str, str] | None = None,
) -> Response:
    now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    body = {"status_code": code, "timestamp": now}
    if data is not None:
        body["data"] = spoken(version_now.get(), data)
    if message:
        body["status_message"] = message
    return JSONResponse(body, status, headers)


# What an answer has from its question. Whom it was to is now whom it is from.
ECHOED = {
    "X-Request-ID": "X-Request-ID",
    "X-Correlation-ID": "X-Correlation-ID",
    "OCPI-from-country-code": "OCPI-to-country-code",
    "OCPI-from-party-id": "OCPI-to-party-id",
    "OCPI-to-country-code": "OCPI-from-country-code",
    "OCPI-to-party-id": "OCPI-from-party-id",
}


class Route(APIRoute):
    """Says no the way OCPI wants it."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def careful(request: Request) -> Response:
            asked = request.url.path.removeprefix(f"{PREFIX}/").partition("/")[0]
            if asked in VERSIONS:
                version_now.set(asked)
            try:
                answered = await handle(request)
            except OcpiError as error:
                answered = answer(status=error.status, code=error.code, message=error.message)
            for name, theirs in ECHOED.items():
                if theirs in request.headers:
                    answered.headers[name] = request.headers[theirs]
            return answered

        return careful


# The same in each version, except for this one address.
start = APIRouter(route_class=Route, include_in_schema=False)
router = APIRouter(route_class=Route, include_in_schema=False)


@dataclass(frozen=True)
class Asking:
    """The partner that a request is from."""

    organisation_id: UUID
    partner_id: UUID
    token_hash: bytes
    state: str
    roaming: Roaming


UNKNOWN = OcpiError(401, 2000, "Unknown token.")


async def who(request: Request) -> Asking:
    roaming: Roaming | None = request.app.state.roaming
    if roaming is None:
        raise OcpiError(404, 2000, "There is no roaming here.")
    kind, _, shown = request.headers.get("Authorization", "").partition(" ")
    if kind.lower() != "token" or not shown:
        raise UNKNOWN
    # Older systems send the token as it is. Ours look like Base64 as well, so both are tried.
    hashes = [hash_token(shown.strip())]
    with contextlib.suppress(binascii.Error, UnicodeDecodeError):
        hashes.insert(0, hash_token(base64.b64decode(shown.strip(), validate=True).decode()))
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        for token_hash in hashes:
            query = select("*").select_from(func.find_partner(token_hash))
            found = (await db.execute(query)).first()
            if found:
                organisation_id, partner_id = found
                await enter(db, organisation_id)
                partner = await db.get_one(Partner, partner_id)
                return Asking(organisation_id, partner_id, token_hash, partner.state, roaming)
    raise UNKNOWN


@start.get("/versions")
async def versions(request: Request) -> Response:
    asking = await who(request)
    return answer(
        [{"version": version, "url": f"{asking.roaming.url}/{version}"} for version in VERSIONS]
    )


@router.get("")
async def details(request: Request) -> Response:
    asking = await who(request)
    version = version_now.get()
    url = f"{asking.roaming.url}/{version}"
    # Which role has no meaning for the credentials, but the field has to be there.
    endpoints = [
        {"identifier": module, "role": role, "url": f"{url}/{module}"}
        for module, role in (
            ("credentials", "SENDER"),
            ("locations", "SENDER"),
            ("tariffs", "SENDER"),
            ("sessions", "SENDER"),
            ("cdrs", "SENDER"),
            ("commands", "RECEIVER"),
            ("tokens", "RECEIVER"),
            ("tokens", "SENDER"),
        )
    ]
    # Theirs, which are found by more than their id, so that they need other addresses than ours.
    endpoints += [
        {"identifier": module, "role": "RECEIVER", "url": f"{url}/yours/{module}"}
        for module in ("locations", "tariffs", "sessions", "cdrs")
    ]
    return answer({"version": version, "endpoints": endpoints})


@router.get("/credentials")
async def get_credentials(request: Request) -> Response:
    asking = await who(request)
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        organisation = await db.get_one(Organisation, asking.organisation_id)
    # The one it has just shown us, because we only keep its hash.
    return answer(asking.roaming.credentials(organisation, _shown(request)))


def _shown(request: Request) -> str:
    shown = request.headers["Authorization"].partition(" ")[2].strip()
    try:
        return base64.b64decode(shown, validate=True).decode()
    except binascii.Error, UnicodeDecodeError:
        return shown


@router.post("/credentials")
async def register(request: Request) -> Response:
    return await _introduce(request, ("invited",))


@router.put("/credentials")
async def update_credentials(request: Request) -> Response:
    return await _introduce(request, ("connected",))


async def _introduce(request: Request, states: tuple[str, ...]) -> Response:
    asking = await who(request)
    if asking.state not in states:
        raise OcpiError(405, 2000, "Use PUT once you are registered, and POST before that.")
    theirs = check(Credentials, await read_json(request))
    try:
        ours = await asking.roaming.introduced(
            asking.organisation_id, asking.partner_id, asking.token_hash, theirs, version_now.get()
        )
    except NoCommonVersion as error:
        raise OcpiError(200, 3002, str(error)) from error
    except PartnerError as error:
        raise OcpiError(200, 3001, f"Your server: {error}") from error
    if ours is None:
        raise UNKNOWN
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        partner = await db.get_one(Partner, asking.partner_id)
        if asking.state == "invited":
            record(db, asking.organisation_id, None, "partner.accepted", name=partner.name)
    return answer(ours)


@router.delete("/credentials")
async def unregister(request: Request) -> Response:
    asking = await who(request)
    if asking.state != "connected":
        raise OcpiError(405, 2000, "You aren't registered.")
    sessions: Sessions = request.app.state.sessions
    async with sessions.begin() as db:
        await enter(db, asking.organisation_id)
        partner = await db.get_one(Partner, asking.partner_id, with_for_update=True)
        if partner.state != "ended":
            partner.state, partner.token_hash, partner.their_token = "ended", None, None
            record(db, asking.organisation_id, None, "partner.left", name=partner.name)
    return answer()


async def read_json(request: Request, *, optional: bool = False) -> Any:
    content = bytearray()
    async for part in request.stream():
        content += part
        if len(content) > MOST_BYTES:
            raise OcpiError(413, 2000, "Too long.")
    if optional and not content:
        return None
    try:
        said = json.loads(content)
    except ValueError as error:
        raise OcpiError(400, 2000, "No JSON.") from error
    return understood(version_now.get(), said)


def check[T: BaseModel](kind: type[T], data: Any) -> T:
    try:
        return kind.model_validate(data)
    except ValidationError as error:
        wrong = ", ".join(".".join(map(str, one["loc"])) for one in error.errors()[:5])
        raise OcpiError(200, 2001, f"Missing or not valid: {wrong or 'all of it'}") from None
