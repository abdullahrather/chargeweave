"""Partners start and stop charging for their drivers, for example from the partner's app.

They get two answers. The first says at once whether we pass it on, the second what the station
said, which can take a while.
"""

import asyncio
import logging
from datetime import timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, StringConstraints
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.charging import GOES_ON
from chargeweave.commands import (
    LIMITS,
    StartCharging,
    StopCharging,
    Unlock,
    send,
    status_of,
)
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.inventory import is_online
from chargeweave.models import (
    ChargingSession,
    Organisation,
    Partner,
    PartnerCommand,
    PartnerPermission,
    Station,
    StationCommand,
)
from chargeweave.roaming.handshake import VERSION, Roaming, Url, route
from chargeweave.roaming.ocpi import Asking, OcpiError, Route, answer, check, read_json
from chargeweave.roaming.outside import PartnerError
from chargeweave.roaming.places import find_evse, place_of
from chargeweave.roaming.pull import Partner as Connected
from chargeweave.roaming.theirs import Id
from chargeweave.roaming.tokens import Token, parties_of
from chargeweave.tenancy import enter, record

log = logging.getLogger(__name__)

EVERY = 1
# If the partner can't be reached, the next try is after so many seconds. Later, the driver has
# seen what happened.
WAIT = [timedelta(seconds=seconds) for seconds in (5, 15, 60)]
LEASE = timedelta(minutes=1)

RESULTS = {
    "accepted": "ACCEPTED",
    "scheduled": "ACCEPTED",
    "rejected": "REJECTED",
    "not_supported": "NOT_SUPPORTED",
    "unanswered": "TIMEOUT",
}

type Party = tuple[str, str]


class StartSession(BaseModel):
    response_url: Url
    token: Token
    location_id: Id
    evse_uid: Id | None = None
    connector_id: Id | None = None
    authorization_reference: Annotated[str, StringConstraints(max_length=36)] | None = None


class StopSession(BaseModel):
    response_url: Url
    session_id: Id


class UnlockConnector(BaseModel):
    response_url: Url
    location_id: Id
    evse_uid: Id
    connector_id: Id


class No(Exception):
    """We don't pass it on."""

    def __init__(self, result: str, why: str) -> None:
        super().__init__(why)
        self.result = result


router = APIRouter(prefix="/ocpi", route_class=Route, include_in_schema=False)


@router.post(f"/{VERSION}/commands/{{command}}")
async def take_command(request: Request, asking: Connected, command: str) -> Response:
    work = {
        "START_SESSION": _start,
        "STOP_SESSION": _stop,
        "UNLOCK_CONNECTOR": _unlock,
    }.get(command.upper())
    if work is None:
        if command.upper() in ("RESERVE_NOW", "CANCEL_RESERVATION"):
            return _said("NOT_SUPPORTED", "Charging points can't be reserved.")
        raise OcpiError(404, 2000, "There is no such command.")
    body = await read_json(request)
    sessions: Sessions = request.app.state.sessions
    try:
        async with sessions.begin() as db:
            await enter(db, asking.organisation_id)
            await work(db, asking, body)
    except No as no:
        return _said(no.result, str(no))
    return _said("ACCEPTED")


def _said(result: str, why: str = "") -> Response:
    # Later than this the second answer doesn't come.
    timeout = int(LIMITS["sent"].total_seconds()) + 5
    described: dict[str, Any] = {"result": result, "timeout": timeout}
    if why:
        described["message"] = [{"language": "en", "text": why}]
    return answer(described)


async def _start(db: AsyncSession, asking: Asking, body: Any) -> None:
    wanted = check(StartSession, body)
    token = wanted.token
    # The partner has allowed it already, so the token isn't checked.
    if (token.country_code, token.party_id) not in await parties_of(db, asking.partner_id):
        raise No("REJECTED", "This token isn't one of yours.")
    found = await find_evse(db, asking.organisation_id, wanted.location_id, wanted.evse_uid)
    if found is None:
        raise No("REJECTED", "Which charging point? There is none with this name.")
    station, evse = found
    if await db.scalar(
        select(ChargingSession.id)
        .where(ChargingSession.station_id == station.id, ChargingSession.evse == evse, GOES_ON)
        .limit(1)
    ):
        raise No("REJECTED", "Another car charges there.")
    place = await place_of(db, station)
    party = (token.country_code, token.party_id)
    what = StartCharging(kind="start", evse=evse)
    command = await _tell(db, asking, station, what, wanted.response_url, party)
    db.add(
        PartnerPermission(
            organisation_id=asking.organisation_id,
            partner_id=asking.partner_id,
            station_id=station.id,
            command_id=command.id,
            country_code=token.country_code,
            party_id=token.party_id,
            type=token.type,
            uid=token.uid,
            contract_id=token.contract_id,
            method="COMMAND",
            reference=wanted.authorization_reference,
            place=place,
        )
    )


async def _stop(db: AsyncSession, asking: Asking, body: Any) -> None:
    wanted = check(StopSession, body)
    try:
        session_id = UUID(wanted.session_id)
    except ValueError:
        raise No("UNKNOWN_SESSION", "There is no such session.") from None
    found = (
        await db.execute(
            select(Station, PartnerPermission, GOES_ON)
            .select_from(ChargingSession)
            .join(PartnerPermission, PartnerPermission.id == ChargingSession.partner_permission_id)
            .join(Station, Station.id == ChargingSession.station_id)
            .where(
                ChargingSession.id == session_id, PartnerPermission.partner_id == asking.partner_id
            )
        )
    ).one_or_none()
    if found is None:
        raise No("UNKNOWN_SESSION", "There is no such session.")
    station, given, goes_on = found
    if not goes_on:
        raise No("REJECTED", "The session is over.")
    what = StopCharging(kind="stop", session_id=session_id)
    party = (given.country_code, given.party_id)
    await _tell(db, asking, station, what, wanted.response_url, party)


async def _unlock(db: AsyncSession, asking: Asking, body: Any) -> None:
    wanted = check(UnlockConnector, body)
    found = await find_evse(db, asking.organisation_id, wanted.location_id, wanted.evse_uid)
    if found is None or not (wanted.connector_id.isdecimal() and int(wanted.connector_id) > 0):
        raise No("REJECTED", "There is no such connector.")
    station, evse = found
    last = (
        await db.execute(
            select(PartnerPermission)
            .select_from(ChargingSession)
            .outerjoin(
                PartnerPermission, PartnerPermission.id == ChargingSession.partner_permission_id
            )
            .where(ChargingSession.station_id == station.id, ChargingSession.evse == evse)
            .order_by(ChargingSession.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    # Else a partner could end what others do there, or have their cable stolen.
    if last is None or last.partner_id != asking.partner_id:
        raise No("REJECTED", "The last driver there wasn't one of yours.")
    what = Unlock(kind="unlock", evse=evse, connector=int(wanted.connector_id))
    party = (last.country_code, last.party_id)
    await _tell(db, asking, station, what, wanted.response_url, party)


async def _tell(
    db: AsyncSession,
    asking: Asking,
    station: Station,
    what: StartCharging | StopCharging | Unlock,
    response_url: str,
    party: Party,
) -> StationCommand:
    if not is_online(station):
        raise No("REJECTED", "The station isn't connected.")
    command = await send(db, station, what)
    country, party_id = party
    db.add(
        PartnerCommand(
            id=command.id,
            organisation_id=asking.organisation_id,
            partner_id=asking.partner_id,
            country_code=country,
            party_id=party_id,
            response_url=response_url,
        )
    )
    record(
        db,
        asking.organisation_id,
        None,
        "station.commanded",
        name=station.name,
        command=what.kind,
    )
    return command


class Answerer:
    """Tells partners what the stations said to their commands."""

    def __init__(self, sessions: Sessions, roaming: Roaming) -> None:
        self._sessions = sessions
        self._roaming = roaming

    async def run(self) -> None:
        while True:
            try:
                await self.go_on()
            except UNREACHABLE as error:
                log.error("partners get no answers without the database: %r", error)
            await asyncio.sleep(EVERY)

    async def go_on(self) -> None:
        async with self._sessions.begin() as db:
            found = await db.execute(
                text("SELECT organisation_id, command_id FROM partner_commands_to_answer()")
            )
            waiting = [(organisation_id, command_id) for organisation_id, command_id in found]
        await asyncio.gather(*(self._careful(*one) for one in waiting))

    async def _careful(self, organisation_id: UUID, command_id: UUID) -> None:
        try:
            await self._answer(organisation_id, command_id)
        except Exception:  # one of them must not hold up the others
            log.exception("the partner got no answer to command %s", command_id)

    async def _answer(self, organisation_id: UUID, command_id: UUID) -> None:
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            asked = await db.scalar(
                update(PartnerCommand)
                .where(
                    PartnerCommand.id == command_id,
                    ~PartnerCommand.answered,
                    PartnerCommand.answer_at <= func.now(),
                )
                .values(answer_at=func.now() + LEASE)
                .returning(PartnerCommand)
            )
            if asked is None:  # another server was quicker
                return
            partner = await db.get_one(Partner, asked.partner_id)
            organisation = await db.get_one(Organisation, organisation_id)
            result = RESULTS[status_of(await db.get_one(StationCommand, command_id))]
        failed = False
        if partner.their_token:  # else it is no partner any more
            try:
                await self._roaming.ask(
                    "POST",
                    asked.response_url,
                    self._roaming.open(partner.their_token),
                    {"result": result},
                    route(organisation, asked.country_code, asked.party_id),
                )
            except PartnerError as error:
                log.warning("partner %s didn't take an answer: %s", partner.id, error)
                failed = True
        again = failed and asked.failures < len(WAIT)
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            await db.execute(
                update(PartnerCommand)
                .where(PartnerCommand.id == command_id)
                .values(
                    answered=not again,
                    failures=PartnerCommand.failures + int(failed),
                    answer_at=func.now() + (WAIT[asked.failures] if again else timedelta()),
                )
            )
