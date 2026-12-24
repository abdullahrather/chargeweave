"""New firmware for all stations of a model.

A few stations get it first. Only when they have come back with the new version, and some time has
passed, the next wave follows. If too many fail, the campaign stops by itself, before the mistake
has reached every station. A station only gets it while nobody charges there, and a site never loses
more than half of its stations at once, as long as it has several.

An update is done when the station says on starting that it has the new version, not when it says
that it has installed something.
"""

import asyncio
import logging
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import (
    AfterValidator,
    AnyUrl,
    BaseModel,
    Field,
    StringConstraints,
    UrlConstraints,
)
from sqlalchemy import ColumnElement, exists, func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import announce
from chargeweave.charging import GOES_ON
from chargeweave.commands import UpdateFirmware, send, status_of
from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.gateway.events import OCCUPIED
from chargeweave.inventory import SILENCE, is_online
from chargeweave.models import (
    ChargingSession,
    Connector,
    FirmwareCampaign,
    FirmwareUpdate,
    Reservation,
    Site,
    Station,
    StationCommand,
    User,
)
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import Action, InOrganisation, enter

log = logging.getLogger(__name__)

EVERY = 5.0
# How many stations of a campaign may be busy with it at the same time.
AT_ONCE = 50
# How long a station may take, from being asked to coming back with the new version.
PATIENCE = timedelta(hours=1)
MANY = 500

type UpdateStatus = Literal[
    "waiting",  # its turn comes later, or it is busy or not connected
    "asked",
    "downloading",
    "installing",
    "done",  # it has said that it has the new version
    "failed",
    "cancelled",  # the campaign was stopped before its turn
]
type Failure = Literal[
    "refused",
    "not_supported",
    "unanswered",
    "download",
    "install",
    "signature",
    "gone",  # it hasn't been seen again
    "old_version",  # it is connected, but doesn't have the new version
]
ACTIVE = ("asked", "downloading", "installing")


class Runner:
    """Lets the campaigns go on."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def run(self) -> None:
        while True:
            try:
                await self.go_on()
            except UNREACHABLE as error:
                log.error("firmware campaigns wait for the database: %r", error)
            await asyncio.sleep(EVERY)

    async def go_on(self) -> None:
        async with self._sessions.begin() as db:
            query = text("SELECT organisation_id, id FROM unfinished_firmware_campaigns()")
            unfinished = (await db.execute(query)).all()
        for organisation_id, campaign_id in unfinished:
            try:
                async with self._sessions.begin() as db:
                    await enter(db, organisation_id)
                    await _go_on(db, campaign_id)
            except Exception:  # one of them must not hold up the others
                log.exception("the firmware campaign %s was held up", campaign_id)


async def _go_on(db: AsyncSession, campaign_id: UUID) -> None:
    # Several servers may run this. The row is locked by one of them, or by who pauses it.
    campaign = await db.scalar(
        select(FirmwareCampaign)
        .where(FirmwareCampaign.id == campaign_id, FirmwareCampaign.finished_at.is_(None))
        .with_for_update(skip_locked=True)
    )
    if campaign is None:
        return
    now = datetime.now(UTC)
    changed = await _give_up_on_late_ones(db, campaign, now)
    counts = await _count(db, campaign_id)
    failed = counts["failed"] - campaign.known_failures
    if not campaign.paused_at and counts["waiting"] and failed >= campaign.most_failures:
        campaign.paused_at, campaign.paused_for = now, "failures"
    active = sum(counts[status] for status in ACTIVE)
    if not campaign.paused_at and counts["waiting"]:
        room = _room(campaign, counts, active, now)
        changed |= await _ask_next(db, campaign, min(room, AT_ONCE - active), now)
        counts = await _count(db, campaign_id)
        active = sum(counts[status] for status in ACTIVE)
    if not counts["waiting"] and not active:
        campaign.finished_at = now
        campaign.paused_at = campaign.paused_for = None
        changed |= set(
            await db.scalars(
                select(FirmwareUpdate.station_id)
                .where(FirmwareUpdate.campaign_id == campaign_id)
                .limit(1)
            )
        )
    await announce(db, {(campaign.organisation_id, station) for station in changed})


async def _count(db: AsyncSession, campaign_id: UUID) -> Counter[str]:
    rows = await db.execute(
        select(FirmwareUpdate.status, func.count())
        .where(FirmwareUpdate.campaign_id == campaign_id)
        .group_by(FirmwareUpdate.status)
    )
    return Counter({status: count for status, count in rows})


async def _give_up_on_late_ones(
    db: AsyncSession, campaign: FirmwareCampaign, now: datetime
) -> set[UUID]:
    """Those that didn't take the command, or haven't come back in time."""
    rows = await db.execute(
        select(FirmwareUpdate, Station, StationCommand)
        .join(Station, Station.id == FirmwareUpdate.station_id)
        .outerjoin(StationCommand, StationCommand.id == FirmwareUpdate.command_id)
        .where(FirmwareUpdate.campaign_id == campaign.id, FirmwareUpdate.status.in_(ACTIVE))
        # The gateway may be writing down what the station says at this moment.
        .with_for_update(of=FirmwareUpdate)
    )
    changed = set()
    for one, station, command in rows:
        failure: Failure | None = None
        said = status_of(command) if command and one.status == "asked" else None
        if said == "rejected":
            failure = "refused"
        elif said in ("not_supported", "unanswered"):
            failure = "not_supported" if said == "not_supported" else "unanswered"
        elif one.asked_at and now > one.asked_at + PATIENCE:
            failure = "old_version" if is_online(station) else "gone"
        if failure:
            one.status, one.failure, one.ended_at = "failed", failure, now
            one.answer = command.answer if said and command else one.answer
            changed.add(station.id)
    await db.flush()
    return changed


def _room(campaign: FirmwareCampaign, counts: Counter[str], active: int, now: datetime) -> int:
    """How many stations may still have their turn in this wave. Begins the next one in time."""
    had_turn = counts.total() - counts["waiting"]
    while True:
        # Rounded up, so that the first wave isn't empty.
        until = -(-counts.total() * campaign.waves[campaign.wave] // 100)
        if had_turn < until:
            return until - had_turn
        if active or campaign.wave == len(campaign.waves) - 1:
            return 0
        campaign.wave_ended_at = campaign.wave_ended_at or now
        if now < campaign.wave_ended_at + timedelta(hours=campaign.wait_hours):
            return 0
        campaign.wave += 1
        campaign.wave_ended_at = None


def _is_idle(now: datetime) -> ColumnElement[bool]:
    """Connected, nobody charges or is about to, and nobody has a charging point kept."""
    busy = exists().where(Connector.station_id == Station.id, Connector.status.in_(OCCUPIED))
    charging = exists().where(ChargingSession.station_id == Station.id, GOES_ON)
    kept = exists().where(
        Reservation.station_id == Station.id,
        Reservation.ended_at.is_(None),
        Reservation.until > now,
    )
    return (
        Station.connection_id.is_not(None)
        & (Station.last_seen_at > now - SILENCE)
        & ~busy
        & ~charging
        & ~kept
    )


async def _ask_next(
    db: AsyncSession, campaign: FirmwareCampaign, room: int, now: datetime
) -> set[UUID]:
    changed: set[UUID] = set()
    if room <= 0:
        return changed
    of_campaign = FirmwareUpdate.campaign_id == campaign.id
    turn = (
        await db.execute(
            select(FirmwareUpdate, Station)
            .join(Station, Station.id == FirmwareUpdate.station_id)
            .where(of_campaign, FirmwareUpdate.status == "waiting", _is_idle(now))
            .order_by(FirmwareUpdate.place)
            .limit(MANY)
        )
    ).all()
    sites = {station.site_id for _, station in turn}
    size = await _by_site(db, sites)
    away = await _by_site(
        db,
        sites,
        exists().where(FirmwareUpdate.station_id == Station.id, FirmwareUpdate.status.in_(ACTIVE)),
    )
    for one, station in turn:
        if room == 0:
            break
        if station.firmware_version == campaign.version:
            # Somebody else has seen to it.
            one.status, one.ended_at = "done", now
        elif away[station.site_id] * 2 < size[station.site_id]:
            command = await send(
                db,
                station,
                UpdateFirmware(kind="update_firmware", address=campaign.address),
                asked_by=campaign.started_by,
            )
            one.status, one.command_id, one.asked_at = "asked", command.id, now
            away[station.site_id] += 1
            room -= 1
        else:
            continue
        changed.add(station.id)
    await db.flush()
    return changed


async def _by_site(
    db: AsyncSession, sites: set[UUID], only: ColumnElement[bool] | None = None
) -> Counter[UUID]:
    query = (
        select(Station.site_id, func.count())
        .where(Station.site_id.in_(sites))
        .group_by(Station.site_id)
    )
    if only is not None:
        query = query.where(only)
    return Counter({site: count for site, count in await db.execute(query)})


def _without_password(address: AnyUrl) -> AnyUrl:
    # Everybody who may read the station's messages would see it.
    if address.username or address.password:
        raise ValueError("no user name or password, please")
    return address


def _rising(waves: list[int]) -> list[int]:
    if waves != sorted(set(waves)) or waves[-1] != 100:
        raise ValueError("each wave has to be larger than the one before, and the last one 100")
    return waves


Said = Annotated[str, StringConstraints(min_length=1, max_length=255)]
Percent = Annotated[int, Field(ge=1, le=100)]


class CampaignIn(BaseModel):
    vendor: Said = Field(description="As its stations say it.")
    model: Said
    version: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
    ] = Field(description="What a station says once it has the new firmware, to the letter.")
    address: Annotated[
        AnyUrl,
        UrlConstraints(
            max_length=512,
            host_required=True,
            allowed_schemes=["https", "http", "ftps", "ftp", "sftp"],
        ),
        AfterValidator(_without_password),
    ] = Field(description="Where the stations get the file. They have to reach it themselves.")
    waves: Annotated[list[Percent], Field(min_length=1, max_length=10), AfterValidator(_rising)] = (
        Field(
            [1, 10, 50, 100],
            description="How many percent of the stations have had their turn after each wave.",
        )
    )
    wait_hours: Annotated[int, Field(ge=0, le=720)] = Field(
        24, description="Between two waves, to see whether the stations work well."
    )
    most_failures: Annotated[int, Field(ge=1, le=10_000)] = Field(
        3, description="With so many failures it pauses by itself."
    )


class CampaignOut(BaseModel):
    id: UUID
    vendor: str
    model: str
    version: str
    address: str
    waves: list[int]
    wait_hours: int
    most_failures: int
    wave: int = Field(description="The wave that is going on. The first one is 0.")
    next_wave_at: datetime | None = Field(description="If it waits for the next wave.")
    started_by: str | None = Field(description="Null once their account is deleted.")
    created_at: datetime
    paused_at: datetime | None
    paused_for: Literal["person", "failures"] | None
    stopped_at: datetime | None
    finished_at: datetime | None
    counts: dict[UpdateStatus, int] = Field(description="How many stations are how far.")


class UpdateOut(BaseModel):
    station_id: UUID
    name: str
    site: str
    firmware_version: str | None = Field(description="What it says it has now.")
    status: UpdateStatus
    failure: Failure | None
    answer: str | None = Field(description="The station's own word for it.")
    asked_at: datetime | None
    ended_at: datetime | None


class VersionCount(BaseModel):
    version: str | None = Field(description="Null if the stations don't say.")
    stations: int


class ModelOut(BaseModel):
    vendor: str
    model: str
    versions: list[VersionCount]


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Firmware"])


@router.get(
    "/firmware",
    operation_id="listFirmware",
    summary="Which models there are, and which firmware their stations have (owners and operators)",
    description="Only stations that have been connected once.",
    responses=problems(401, 403, 404, 422),
)
async def list_firmware(tenant: InOrganisation) -> list[ModelOut]:
    async with tenant.may("firmware.manage") as db:
        rows = await db.execute(
            select(Station.vendor, Station.model, Station.firmware_version, func.count())
            .where(Station.organisation_id == tenant.id)
            .group_by(Station.vendor, Station.model, Station.firmware_version)
            .order_by(Station.vendor, Station.model, func.count().desc(), Station.firmware_version)
        )
        models: dict[tuple[str, str], ModelOut] = {}
        for vendor, model, version, count in rows:
            if not vendor or not model:
                continue
            known = models.setdefault(
                (vendor, model), ModelOut(vendor=vendor, model=model, versions=[])
            )
            known.versions.append(VersionCount(version=version, stations=count))
        return list(models.values())


@router.post(
    "/firmware-campaigns",
    status_code=201,
    operation_id="startFirmwareCampaign",
    summary="Give all stations of a model a new firmware (owners and operators)",
    description="In waves, and to each station only while nobody charges there. Stations that have "
    "this version already are left out.",
    responses=problems(401, 403, 404, 409, 422),
)
async def start_firmware_campaign(tenant: InOrganisation, body: CampaignIn) -> CampaignOut:
    async with tenant.may("firmware.manage") as db:
        # In no order that means anything, so that the first wave isn't one site.
        stations = (
            await db.scalars(
                select(Station.id)
                .where(
                    Station.organisation_id == tenant.id,
                    Station.vendor == body.vendor,
                    Station.model == body.model,
                    Station.firmware_version.is_distinct_from(body.version),
                )
                .order_by(func.random())
            )
        ).all()
        if not stations:
            raise Problem(409, "nothing_to_update", "No station of this model needs this version.")
        campaign = FirmwareCampaign(
            organisation_id=tenant.id,
            started_by=tenant.user.id,
            **body.model_dump(exclude={"address"}),
            address=str(body.address),
        )
        db.add(campaign)
        try:
            await db.flush()
        except IntegrityError as error:
            detail = "Another campaign for this model is still going on."
            raise Problem(409, "campaign_running", detail) from error
        await db.execute(
            insert(FirmwareUpdate),
            [
                {
                    "campaign_id": campaign.id,
                    "station_id": station,
                    "organisation_id": tenant.id,
                    "place": place,
                }
                for place, station in enumerate(stations)
            ],
        )
        tenant.record(
            db,
            "firmware.started",
            name=body.model,
            version=body.version,
            count=str(len(stations)),
        )
        return (await _describe(db, [(campaign, tenant.user.name)]))[0]


@router.get(
    "/firmware-campaigns",
    operation_id="listFirmwareCampaigns",
    summary="The last 20 firmware campaigns (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def list_firmware_campaigns(tenant: InOrganisation) -> list[CampaignOut]:
    async with tenant.may("firmware.manage") as db:
        rows = await db.execute(
            select(FirmwareCampaign, User.name)
            .outerjoin(User, User.id == FirmwareCampaign.started_by)
            .where(FirmwareCampaign.organisation_id == tenant.id)
            .order_by(FirmwareCampaign.finished_at.is_not(None), FirmwareCampaign.id.desc())
            .limit(20)
        )
        return await _describe(db, [(campaign, name) for campaign, name in rows])


@router.get(
    "/firmware-campaigns/{campaign_id}",
    operation_id="getFirmwareCampaign",
    summary="How far a firmware campaign is (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def get_firmware_campaign(tenant: InOrganisation, campaign_id: UUID) -> CampaignOut:
    async with tenant.may("firmware.manage") as db:
        return await _show(db, tenant.id, campaign_id)


@router.get(
    "/firmware-campaigns/{campaign_id}/stations",
    operation_id="listFirmwareUpdates",
    summary="What became of a firmware campaign at each station (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def list_firmware_updates(
    tenant: InOrganisation,
    campaign_id: UUID,
    status: Annotated[
        list[UpdateStatus] | None, Query(description="Only those that are so far.", max_length=20)
    ] = None,
    skip: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[UpdateOut]:
    query = (
        select(
            FirmwareUpdate.station_id,
            Station.name,
            Site.name.label("site"),
            Station.firmware_version,
            FirmwareUpdate.status,
            FirmwareUpdate.failure,
            FirmwareUpdate.answer,
            FirmwareUpdate.asked_at,
            FirmwareUpdate.ended_at,
        )
        .join(Station, Station.id == FirmwareUpdate.station_id)
        .join(Site, Site.id == Station.site_id)
        .where(FirmwareUpdate.campaign_id == campaign_id)
        .order_by(FirmwareUpdate.place)
        .offset(skip)
        .limit(limit)
    )
    if status:
        query = query.where(FirmwareUpdate.status.in_(status))
    async with tenant.may("firmware.manage") as db:
        await _find(db, tenant.id, campaign_id)
        rows = await db.execute(query)
        return [UpdateOut.model_validate(row, from_attributes=True) for row in rows]


class CampaignChange(BaseModel):
    do: Literal["pause", "go_on", "try_again", "stop"] = Field(
        description="`try_again` goes on too, and gives those that failed another turn, also once "
        "it has finished, unless the model has had a newer campaign. After `stop` it can't go on. "
        "Stations that were asked already finish in any case."
    )


WRITTEN: dict[str, Action] = {
    "pause": "firmware.paused",
    "go_on": "firmware.went_on",
    "try_again": "firmware.went_on",
    "stop": "firmware.stopped",
}


@router.post(
    "/firmware-campaigns/{campaign_id}/changes",
    operation_id="changeFirmwareCampaign",
    summary="Pause a firmware campaign, let it go on, or stop it (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_firmware_campaign(
    tenant: InOrganisation, campaign_id: UUID, body: CampaignChange
) -> CampaignOut:
    async with tenant.may("firmware.manage") as db:
        campaign = await _find(db, tenant.id, campaign_id, lock=True)
        again = body.do == "try_again" and not await _has_newer(db, campaign)
        if campaign.stopped_at or (campaign.finished_at and not again):
            raise Problem(409, "campaign_over", "This campaign is over.")
        of_campaign = FirmwareUpdate.campaign_id == campaign_id
        match body.do:
            case "pause":
                if not campaign.paused_at:
                    campaign.paused_at, campaign.paused_for = datetime.now(UTC), "person"
            case "go_on" | "try_again":
                if body.do == "try_again":
                    await db.execute(
                        update(FirmwareUpdate)
                        .where(of_campaign, FirmwareUpdate.status == "failed")
                        .values(
                            status="waiting",
                            failure=None,
                            answer=None,
                            command_id=None,
                            asked_at=None,
                            ended_at=None,
                        )
                    )
                campaign.paused_at = campaign.paused_for = campaign.finished_at = None
                # Those are known now. Only new ones pause it again.
                campaign.known_failures = (await _count(db, campaign_id))["failed"]
            case "stop":
                await db.execute(
                    update(FirmwareUpdate)
                    .where(of_campaign, FirmwareUpdate.status == "waiting")
                    .values(status="cancelled", ended_at=func.now())
                )
                campaign.stopped_at = datetime.now(UTC)
                campaign.paused_at = campaign.paused_for = None
        tenant.record(db, WRITTEN[body.do], name=campaign.model, version=campaign.version)
        await db.flush()
        return await _show(db, tenant.id, campaign_id)


async def _has_newer(db: AsyncSession, campaign: FirmwareCampaign) -> bool:
    """Whether trying again could take a newer firmware away from stations."""
    newer = exists().where(
        FirmwareCampaign.organisation_id == campaign.organisation_id,
        FirmwareCampaign.vendor == campaign.vendor,
        FirmwareCampaign.model == campaign.model,
        FirmwareCampaign.id > campaign.id,
    )
    return bool(await db.scalar(select(newer)))


async def _find(
    db: AsyncSession, organisation_id: UUID, campaign_id: UUID, *, lock: bool = False
) -> FirmwareCampaign:
    query = select(FirmwareCampaign).where(
        FirmwareCampaign.organisation_id == organisation_id, FirmwareCampaign.id == campaign_id
    )
    campaign = await db.scalar(query.with_for_update() if lock else query)
    if campaign is None:
        raise not_found()
    return campaign


async def _show(db: AsyncSession, organisation_id: UUID, campaign_id: UUID) -> CampaignOut:
    campaign = await _find(db, organisation_id, campaign_id)
    name = await db.scalar(select(User.name).where(User.id == campaign.started_by))
    return (await _describe(db, [(campaign, name)]))[0]


async def _describe(
    db: AsyncSession, campaigns: list[tuple[FirmwareCampaign, str | None]]
) -> list[CampaignOut]:
    counts: dict[UUID, dict[str, int]] = {campaign.id: {} for campaign, _ in campaigns}
    for campaign_id, status, count in await db.execute(
        select(FirmwareUpdate.campaign_id, FirmwareUpdate.status, func.count())
        .where(FirmwareUpdate.campaign_id.in_(counts))
        .group_by(FirmwareUpdate.campaign_id, FirmwareUpdate.status)
    ):
        counts[campaign_id][status] = count
    return [
        CampaignOut.model_validate(
            {
                **{
                    name: getattr(campaign, name)
                    for name in CampaignOut.model_fields
                    if name not in ("started_by", "counts", "next_wave_at")
                },
                "started_by": person,
                "counts": counts[campaign.id],
                "next_wave_at": campaign.wave_ended_at + timedelta(hours=campaign.wait_hours)
                if campaign.wave_ended_at and not campaign.finished_at and not campaign.stopped_at
                else None,
            }
        )
        for campaign, person in campaigns
    ]
