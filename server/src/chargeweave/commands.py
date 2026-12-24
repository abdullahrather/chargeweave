"""Telling stations what to do.

The API saves a command and notifies the gateways through PostgreSQL. The one the station is
connected to sends it on and saves the answer.
"""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid7

from fastapi import APIRouter
from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.charging import GOES_ON
from chargeweave.inventory import find_station, is_online
from chargeweave.models import ChargingSession, Station, StationCommand
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation, Tenant

# PostgreSQL's name for the notifications: "organisation station command".
CHANNEL = "station_commands"
# Later than this, a command isn't sent any more: who gave it has given up on it.
LIFETIME = timedelta(seconds=30)
# How long a station may take to answer.
ANSWER_SECONDS = 30.0

# How long a command may have a status before something must have gone wrong.
LIMITS = {"waiting": LIFETIME, "sent": LIFETIME + timedelta(seconds=ANSWER_SECONDS + 5)}

type CommandStatus = Literal[
    # The first three only happen to commands for many stations.
    "queued",  # its turn comes later
    "cancelled",  # stopped before its turn
    "offline",  # the station wasn't connected when its turn came
    "waiting",  # not sent yet
    "sent",
    "accepted",
    "scheduled",  # once the car has finished
    "rejected",
    "not_supported",
    "unanswered",
]

Evse = Annotated[int, Field(ge=1, le=1000)]


class StartCharging(BaseModel):
    kind: Literal["start"]
    evse: Evse


class StopCharging(BaseModel):
    kind: Literal["stop"]
    session_id: UUID


class Unlock(BaseModel):
    """Lets go of a stuck cable."""

    kind: Literal["unlock"]
    evse: Evse
    connector: Annotated[int, Field(ge=1, le=1000)] = 1


class Restart(BaseModel):
    kind: Literal["restart"]
    at_once: bool = Field(False, description="Even while cars are charging.")


class SetAvailability(BaseModel):
    kind: Literal["set_availability"]
    available: bool
    evse: Evse | None = Field(None, description="Null for the whole station.")


class Reserve(BaseModel):
    """Has a charging point kept for a card. See reservations.py."""

    kind: Literal["reserve"]
    evse: Evse
    until: datetime


class CancelReservation(BaseModel):
    kind: Literal["cancel_reservation"]
    reservation_id: UUID


class UpdateFirmware(BaseModel):
    """Has the station get and install a new firmware. See firmware.py."""

    kind: Literal["update_firmware"]
    address: str


def firmware_number(command_id: UUID) -> int:
    """What OCPP 2.0.1 calls the update, so that its reports aren't taken for another one's."""
    return command_id.int & 0x7FFFFFFF


def card_number(command_id: UUID) -> str:
    """Stands in for a card when someone presses start: 20 characters are what OCPP 1.6 takes."""
    return command_id.hex[-20:].upper()


type Command = Annotated[
    StartCharging | StopCharging | Unlock | Restart | SetAvailability, Field(discriminator="kind")
]
# Also those that have a request of their own.
type AnyCommand = Annotated[
    StartCharging
    | StopCharging
    | Unlock
    | Restart
    | SetAvailability
    | Reserve
    | CancelReservation
    | UpdateFirmware,
    Field(discriminator="kind"),
]
COMMAND: TypeAdapter[AnyCommand] = TypeAdapter(AnyCommand)


class CommandOut(BaseModel):
    id: UUID
    command: AnyCommand
    status: CommandStatus
    answer: str | None = Field(description="The station's own word for it.")
    created_at: datetime


router = APIRouter(
    prefix="/organisations/{organisation_id}/stations/{station_id}/commands", tags=["Commands"]
)


@router.post(
    "",
    status_code=202,
    operation_id="commandStation",
    summary="Tell a station to do something (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def command_station(tenant: InOrganisation, station_id: UUID, body: Command) -> CommandOut:
    async with tenant.may("stations.operate") as db:
        station = await find_station(db, tenant.id, station_id)
        if isinstance(body, StopCharging) and not await db.scalar(
            select(ChargingSession.id).where(
                ChargingSession.id == body.session_id,
                ChargingSession.organisation_id == tenant.id,
                ChargingSession.station_id == station_id,
                GOES_ON,
            )
        ):
            raise Problem(409, "session_over", "This session isn't going on at the station.")
        return await give(tenant, db, station, body)


async def give(
    tenant: Tenant,
    db: AsyncSession,
    station: Station,
    what: AnyCommand,
    remember: Callable[[StationCommand], Awaitable[None]] | None = None,
) -> CommandOut:
    """Has the command sent when the transaction ends. `remember` saves what belongs to it."""
    if not is_online(station):
        raise Problem(409, "station_offline", "The station is not connected.")
    command = await send(db, station, what, asked_by=tenant.user.id)
    tenant.record(db, "station.commanded", name=station.name, command=what.kind)
    if remember:
        await remember(command)
    await db.flush()
    return _out(command)


async def send(
    db: AsyncSession, station: Station, what: AnyCommand, *, asked_by: UUID | None = None
) -> StationCommand:
    """The same without asking whether it may be."""
    command_id = uuid7()
    command = StationCommand(
        id=command_id,
        organisation_id=station.organisation_id,
        station_id=station.id,
        command=what.model_dump(mode="json"),
        asked_by=asked_by,
        card_number=card_number(command_id) if isinstance(what, StartCharging) else None,
    )
    db.add(command)
    await db.flush()
    names = f"{station.organisation_id} {station.id} {command_id}"
    await db.execute(select(func.pg_notify(CHANNEL, names)))
    return command


@router.get(
    "/{command_id}",
    operation_id="getStationCommand",
    summary="What became of a command",
    responses=problems(401, 404, 422),
)
async def get_station_command(
    tenant: InOrganisation, station_id: UUID, command_id: UUID
) -> CommandOut:
    async with tenant.as_anyone() as db:
        command = await db.scalar(
            select(StationCommand).where(
                StationCommand.organisation_id == tenant.id,
                StationCommand.station_id == station_id,
                StationCommand.id == command_id,
            )
        )
        if command is None:
            raise not_found()
        return _out(command)


def status_of(command: StationCommand) -> str:
    # The gateway may have gone away in the middle.
    limit = LIMITS.get(command.status)
    if limit and datetime.now(UTC) > command.created_at + limit:
        return "unanswered"
    return command.status


def _out(command: StationCommand) -> CommandOut:
    return CommandOut.model_validate(
        {
            "id": command.id,
            "command": command.command,
            "status": status_of(command),
            "answer": command.answer,
            "created_at": command.created_at,
        }
    )
