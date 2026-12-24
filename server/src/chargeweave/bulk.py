"""The same command for many stations.

Each station gets a command of its own, which waits in a queue. The server lets a few of them out at
a time, so that a mistake can be stopped before it has reached every station, and so that they don't
all restart at once. It goes on without the page that started it.
"""

import asyncio
import logging
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid7

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, TypeAdapter
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import announce
from chargeweave.commands import CHANNEL, LIMITS, CommandStatus, Restart, SetAvailability
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.inventory import is_online
from chargeweave.models import BulkCommand, Site, Station, StationCommand, User, sorted_as_read
from chargeweave.problems import not_found, problems
from chargeweave.tenancy import InOrganisation, enter

log = logging.getLogger(__name__)

EVERY = 1.0
# How many stations may be busy with the same bulk command.
AT_ONCE = 10
MOST_STATIONS = 10_000

type ForMany = Annotated[Restart | SetAvailability, Field(discriminator="kind")]
FOR_MANY: TypeAdapter[ForMany] = TypeAdapter(ForMany)

ON_THE_WAY = ("waiting", "sent")


class Runner:
    """Lets the commands out of the queue."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def run(self) -> None:
        while True:
            try:
                await self.go_on()
            except UNREACHABLE as error:
                log.error("bulk commands wait for the database: %r", error)
            await asyncio.sleep(EVERY)

    async def go_on(self) -> None:
        async with self._sessions.begin() as db:
            unfinished = (
                await db.execute(text("SELECT organisation_id, id FROM unfinished_bulk_commands()"))
            ).all()
        for organisation_id, bulk_id in unfinished:
            try:
                async with self._sessions.begin() as db:
                    await enter(db, organisation_id)
                    await _go_on(db, organisation_id, bulk_id)
            except Exception:  # one of them must not hold up the others
                log.exception("the bulk command %s was held up", bulk_id)


async def _go_on(db: AsyncSession, organisation_id: UUID, bulk_id: UUID) -> None:
    # Several servers may run this. The row is locked by one of them, and by whoever stops it.
    bulk = await db.scalar(
        select(BulkCommand)
        .where(BulkCommand.id == bulk_id, BulkCommand.finished_at.is_(None))
        .with_for_update(skip_locked=True)
    )
    if bulk is None:
        return
    of_bulk = StationCommand.bulk_id == bulk_id
    # The gateway may have gone away in the middle.
    now = datetime.now(UTC)
    changed: set[UUID] = set()
    for status, limit in LIMITS.items():
        lost = await db.scalars(
            update(StationCommand)
            .where(
                of_bulk, StationCommand.status == status, StationCommand.created_at < now - limit
            )
            .values(status="unanswered")
            .returning(StationCommand.station_id)
        )
        changed.update(lost)
    busy = await db.scalar(
        select(func.count()).where(of_bulk, StationCommand.status.in_(ON_THE_WAY))
    )
    free = AT_ONCE - (busy or 0)
    # Stations that aren't connected take no place, so many of them are done with at once.
    while free > 0:
        turn = (
            await db.execute(
                select(StationCommand, Station)
                .join(Station, Station.id == StationCommand.station_id)
                .where(of_bulk, StationCommand.status == "queued")
                .order_by(StationCommand.id)
                .limit(100)
            )
        ).all()
        if not turn:
            break
        for command, station in turn:
            if not is_online(station):
                command.status = "offline"
                changed.add(station.id)
            elif free > 0:
                free -= 1
                command.status = "waiting"
                # Its time to be sent begins now.
                command.created_at = func.now()
                note = f"{organisation_id} {station.id} {command.id}"
                await db.execute(select(func.pg_notify(CHANNEL, note)))
        await db.flush()
    left = await db.scalar(
        select(func.count()).where(of_bulk, StationCommand.status.in_(("queued", *ON_THE_WAY)))
    )
    if not left:
        bulk.finished_at = func.now()
        # The page about it follows its stations.
        changed.add(
            await db.scalar(select(StationCommand.station_id).where(of_bulk).limit(1)) or bulk_id
        )
    await _announce(db, organisation_id, changed)


async def _announce(db: AsyncSession, organisation_id: UUID, stations: Iterable[UUID]) -> None:
    await announce(db, {(organisation_id, station) for station in stations})


class BulkIn(BaseModel):
    command: ForMany
    station_ids: Annotated[set[UUID], Field(min_length=1, max_length=MOST_STATIONS)]


class BulkOut(BaseModel):
    id: UUID
    command: ForMany
    asked_by: str | None = Field(description="Their name; null once their account is deleted.")
    created_at: datetime
    stopped_at: datetime | None = Field(description="When someone stopped it half-way.")
    finished_at: datetime | None
    counts: dict[CommandStatus, int] = Field(description="How many stations are how far.")


class BulkStation(BaseModel):
    station_id: UUID
    name: str
    site: str
    status: CommandStatus
    answer: str | None = Field(description="The station's own word for it.")


router = APIRouter(prefix="/organisations/{organisation_id}/bulk-commands", tags=["Commands"])


@router.post(
    "",
    status_code=202,
    operation_id="commandStations",
    summary="Tell many stations the same (owners and operators)",
    description="They are told a few at a time. Those that aren't connected are left out.",
    responses=problems(401, 403, 404, 422),
)
async def command_stations(tenant: InOrganisation, body: BulkIn) -> BulkOut:
    async with tenant.may("network.manage") as db:
        known = await db.scalar(
            select(func.count()).where(
                Station.organisation_id == tenant.id, Station.id.in_(body.station_ids)
            )
        )
        if known != len(body.station_ids):
            raise not_found()
        command = body.command.model_dump(mode="json")
        bulk = BulkCommand(organisation_id=tenant.id, command=command, asked_by=tenant.user.id)
        db.add(bulk)
        await db.flush()
        # In the order of the list on the page.
        ordered = await db.scalars(
            select(Station.id)
            .join(Site, Site.id == Station.site_id)
            .where(Station.id.in_(body.station_ids))
            .order_by(sorted_as_read(Site.name), Site.id, sorted_as_read(Station.name), Station.id)
        )
        await db.execute(
            insert(StationCommand),
            [
                {
                    "id": uuid7(),
                    "organisation_id": tenant.id,
                    "station_id": station_id,
                    "bulk_id": bulk.id,
                    "command": command,
                    "status": "queued",
                    "asked_by": tenant.user.id,
                }
                for station_id in ordered
            ],
        )
        tenant.record(
            db, "stations.commanded", count=str(len(body.station_ids)), command=body.command.kind
        )
        [out] = await _describe(db, [(bulk, tenant.user.name)])
        return out


@router.get(
    "",
    operation_id="listBulkCommands",
    summary="The last 20 bulk commands (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def list_bulk_commands(tenant: InOrganisation) -> list[BulkOut]:
    async with tenant.may("network.manage") as db:
        rows = await db.execute(
            select(BulkCommand, User.name)
            .outerjoin(User, User.id == BulkCommand.asked_by)
            .where(BulkCommand.organisation_id == tenant.id)
            .order_by(BulkCommand.id.desc())
            .limit(20)
        )
        return await _describe(db, [(bulk, name) for bulk, name in rows])


@router.get(
    "/{bulk_id}",
    operation_id="getBulkCommand",
    summary="How far a bulk command is (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def get_bulk_command(tenant: InOrganisation, bulk_id: UUID) -> BulkOut:
    async with tenant.may("network.manage") as db:
        row = (
            await db.execute(
                select(BulkCommand, User.name)
                .outerjoin(User, User.id == BulkCommand.asked_by)
                .where(BulkCommand.organisation_id == tenant.id, BulkCommand.id == bulk_id)
            )
        ).one_or_none()
        if row is None:
            raise not_found()
        [out] = await _describe(db, [(row[0], row[1])])
        return out


@router.get(
    "/{bulk_id}/stations",
    operation_id="listBulkStations",
    summary="What became of a bulk command at each station (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def list_bulk_stations(
    tenant: InOrganisation,
    bulk_id: UUID,
    status: Annotated[
        list[CommandStatus] | None, Query(description="Only those that are so far.", max_length=20)
    ] = None,
    after: Annotated[
        UUID | None, Query(description="The last station of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[BulkStation]:
    of_bulk = StationCommand.bulk_id == bulk_id
    query = (
        select(
            Station.id.label("station_id"),
            Station.name,
            Site.name.label("site"),
            StationCommand.status,
            StationCommand.answer,
        )
        .join(Station, Station.id == StationCommand.station_id)
        .join(Site, Site.id == Station.site_id)
        .where(of_bulk)
        .order_by(StationCommand.id)
        .limit(limit)
    )
    if status:
        query = query.where(StationCommand.status.in_(status))
    if after:
        last = select(StationCommand.id).where(of_bulk, StationCommand.station_id == after)
        query = query.where(StationCommand.id > last.scalar_subquery())
    async with tenant.may("network.manage") as db:
        await _find(db, tenant.id, bulk_id)
        rows = await db.execute(query)
        return [BulkStation.model_validate(row, from_attributes=True) for row in rows]


@router.post(
    "/{bulk_id}/stop",
    status_code=204,
    operation_id="stopBulkCommand",
    summary="Don't tell the stations that still wait for their turn (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def stop_bulk_command(tenant: InOrganisation, bulk_id: UUID) -> None:
    async with tenant.may("network.manage") as db:
        bulk = await _find(db, tenant.id, bulk_id, lock=True)
        stopped = set(
            await db.scalars(
                update(StationCommand)
                .where(StationCommand.bulk_id == bulk_id, StationCommand.status == "queued")
                .values(status="cancelled")
                .returning(StationCommand.station_id)
            )
        )
        if stopped:
            bulk.stopped_at = func.now()
            await _announce(db, tenant.id, stopped)


async def _find(
    db: AsyncSession, organisation_id: UUID, bulk_id: UUID, *, lock: bool = False
) -> BulkCommand:
    query = select(BulkCommand).where(
        BulkCommand.organisation_id == organisation_id, BulkCommand.id == bulk_id
    )
    bulk = await db.scalar(query.with_for_update() if lock else query)
    if bulk is None:
        raise not_found()
    return bulk


async def _describe(db: AsyncSession, bulks: list[tuple[BulkCommand, str | None]]) -> list[BulkOut]:
    counts: dict[UUID, dict[str, int]] = {bulk.id: {} for bulk, _ in bulks}
    for bulk_id, status, count in await db.execute(
        select(StationCommand.bulk_id, StationCommand.status, func.count())
        .where(StationCommand.bulk_id.in_(counts))
        .group_by(StationCommand.bulk_id, StationCommand.status)
    ):
        if bulk_id:
            counts[bulk_id][status] = count
    return [
        BulkOut.model_validate(
            {
                "id": bulk.id,
                "command": bulk.command,
                "asked_by": person,
                "created_at": bulk.created_at,
                "stopped_at": bulk.stopped_at,
                "finished_at": bulk.finished_at,
                "counts": counts[bulk.id],
            }
        )
        for bulk, person in bulks
    ]
