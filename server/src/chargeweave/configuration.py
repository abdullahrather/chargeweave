"""What the settings of stations should be, and where they are different.

People say what a setting should be at all stations of a model. The gateway asks the stations for
these settings, and only these: the whole configuration of some stations has passwords in it.
Nothing is set back by itself, because somebody may have had a reason. A person says so, and then
the gateway changes it.
"""

from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import AfterValidator, BaseModel, Field, StringConstraints
from sqlalchemy import ColumnElement, delete, exists, false, func, insert, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.inventory import find_station, is_online
from chargeweave.models import ModelSetting, Site, Station, StationSetting, sorted_as_read
from chargeweave.problems import Problem, problems
from chargeweave.tenancy import InOrganisation

# PostgreSQL's name for the notifications: "organisation", or "organisation station".
CHANNEL = "station_settings"
MOST = 50

# Everybody who may read a station's messages would see it, and the station couldn't sign in.
SECRETS = ("password", "authorizationkey", "secret", "passphrase")
# Chargeweave switches these on itself wherever it can. See gateway/card_lists.py.
OURS = {
    "localauthlistenabled",
    "localauthorizeoffline",
    "localauthlistctrlr.enabled",
    "authctrlr.localauthorizeoffline",
}


def _allowed(name: str) -> str:
    small = name.lower()
    if any(secret in small for secret in SECRETS):
        raise ValueError("no passwords, please")
    if small in OURS:
        raise ValueError("Chargeweave sees to this setting itself")
    return name


def same(one: str, other: str) -> bool:
    """Whether two values mean the same. Stations write True or true, 60 or 60.0."""
    a, b = one.strip(), other.strip()
    if a == b or (a.lower() == b.lower() and a.lower() in {"true", "false"}):
        return True
    if "," in a and "," in b:
        # Such as what to measure. The order doesn't matter.
        parts = ([part.strip() for part in value.split(",")] for value in (a, b))
        return Counter(next(parts)) == Counter(next(parts))
    try:
        # What isn't finite isn't a number but a word.
        x, y = Decimal(a), Decimal(b)
        return x.is_finite() and y.is_finite() and x == y
    except InvalidOperation:
        return False


class SettingIn(BaseModel):
    name: Annotated[
        str,
        StringConstraints(pattern=r"^[\x21-\x7e]+$", max_length=101),
        AfterValidator(_allowed),
    ] = Field(
        description="As the station calls it: a key in OCPP 1.6, such as `HeartbeatInterval`, or "
        "component and variable in 2.0.1 and 2.1, such as `OCPPCommCtrlr.HeartbeatInterval`."
    )
    value: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


def _once(settings: list[SettingIn]) -> list[SettingIn]:
    if len({setting.name.lower() for setting in settings}) < len(settings):
        raise ValueError("each setting only once")
    return settings


Said = Annotated[str, StringConstraints(min_length=1, max_length=255)]


class ModelSettingsIn(BaseModel):
    vendor: Said = Field(description="As its stations say it.")
    model: Said
    settings: Annotated[list[SettingIn], Field(max_length=MOST), AfterValidator(_once)] = Field(
        description="All of them. Those that are left out aren't looked after any more."
    )


class SaidValue(BaseModel):
    value: str | None = Field(description="Null if they have the setting, but don't tell.")
    stations: int


class ModelSettingOut(BaseModel):
    name: str
    value: str
    as_wanted: int = Field(description="So many stations have this value.")
    different: int
    unknown: int = Field(description="So many don't have such a setting.")
    not_read: int = Field(description="So many haven't been asked yet.")
    others: list[SaidValue] = Field(description="The most frequent other values, at most five.")


class ModelSettingsOut(BaseModel):
    vendor: str
    model: str
    stations: int
    ocpp_versions: list[str]
    settings: list[ModelSettingOut]


class StationSettingOut(BaseModel):
    name: str
    wanted: str
    said: str | None
    known: bool | None = Field(
        description="Whether the station has such a setting. Null: not asked yet."
    )
    same: bool | None = Field(description="Null if that isn't known.")
    read_at: datetime | None
    asked_at: datetime | None = Field(
        description="Since when it is to be set back. Null again once that has worked."
    )
    answer: str | None = Field(
        description="The station's own word for it, such as `RebootRequired`. Null: not sent yet."
    )


class DifferentStation(BaseModel):
    station_id: UUID
    name: str
    site: str
    online: bool
    different: list[StationSettingOut]


class SetBack(BaseModel):
    vendor: Said
    model: Said
    station_id: UUID | None = Field(None, description="Null for all stations of the model.")
    name: Annotated[str, StringConstraints(max_length=101)] | None = Field(
        None, description="Null for all settings."
    )


class SetBackOut(BaseModel):
    settings: int = Field(description="So many settings are changed, at all stations together.")


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Station settings"])


async def tell_gateways(
    db: AsyncSession, organisation_id: UUID, station_id: UUID | None = None
) -> None:
    names = f"{organisation_id} {station_id}" if station_id else str(organisation_id)
    await db.execute(select(func.pg_notify(CHANNEL, names)))


@router.get(
    "/station-settings",
    operation_id="listModelSettings",
    summary="What the settings of each model should be, and what they are (owners and operators)",
    description="Only models of stations that have been connected once.",
    responses=problems(401, 403, 404, 422),
)
async def list_model_settings(tenant: InOrganisation) -> list[ModelSettingsOut]:
    async with tenant.may("network.manage") as db:
        return await _describe(db, tenant.id)


@router.put(
    "/station-settings",
    operation_id="setModelSettings",
    summary="Say what the settings of a model should be (owners and operators)",
    description="The stations are asked what they are now. Nothing is changed at them yet.",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_model_settings(tenant: InOrganisation, body: ModelSettingsIn) -> ModelSettingsOut:
    async with tenant.may("network.manage") as db:
        of_model = (
            ModelSetting.organisation_id == tenant.id,
            ModelSetting.vendor == body.vendor,
            ModelSetting.model == body.model,
        )
        if not await db.scalar(
            select(exists().where(*_is_model(tenant.id, body.vendor, body.model)))
        ):
            raise Problem(409, "unknown_model", "No station says that it is of this model.")
        # One at a time, or two people could each save half of a list.
        key = func.hashtextextended(f"{tenant.id} {body.vendor} {body.model}", 0)
        await db.execute(select(func.pg_advisory_xact_lock(key)))
        before = {
            name: value
            for name, value in await db.execute(
                select(ModelSetting.name, ModelSetting.value).where(*of_model)
            )
        }
        wanted = {setting.name: setting.value for setting in body.settings}
        if wanted != before:
            await db.execute(delete(ModelSetting).where(*of_model))
            if wanted:
                about = {"organisation_id": tenant.id, "vendor": body.vendor, "model": body.model}
                await db.execute(
                    insert(ModelSetting),
                    [about | {"name": name, "value": value} for name, value in wanted.items()],
                )
            stations = select(Station.id).where(*_is_model(tenant.id, body.vendor, body.model))
            of_stations = StationSetting.station_id.in_(stations)
            await db.execute(
                delete(StationSetting).where(of_stations, StationSetting.name.not_in(wanted)),
                execution_options={"synchronize_session": False},
            )
            # Whoever wanted them set back meant another value.
            changed = [name for name, value in wanted.items() if before.get(name, value) != value]
            await db.execute(
                update(StationSetting)
                .where(of_stations, StationSetting.name.in_(changed))
                .values(asked_at=None, answer=None),
                execution_options={"synchronize_session": False},
            )
            tenant.record(db, "settings.changed", name=body.model, count=str(len(wanted)))
            await tell_gateways(db, tenant.id)
        [described] = await _describe(db, tenant.id, (body.vendor, body.model))
        return described


@router.get(
    "/station-settings/stations",
    operation_id="listDifferentStations",
    summary="The stations of a model with other settings than they should have "
    "(owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def list_different_stations(
    tenant: InOrganisation,
    vendor: Said,
    model: Said,
    skip: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[DifferentStation]:
    async with tenant.may("network.manage") as db:
        wanted = await _wanted(db, tenant.id, vendor, model)
        different = await _different_values(db, _is_model(tenant.id, vendor, model), wanted)
        stations = (
            await db.execute(
                select(Station, Site.name)
                .join(Site, Site.id == Station.site_id)
                .where(
                    *_is_model(tenant.id, vendor, model),
                    exists().where(StationSetting.station_id == Station.id, _is_one_of(different)),
                )
                .order_by(sorted_as_read(Station.name), Station.id)
                .offset(skip)
                .limit(limit)
            )
        ).all()
        said = await _said_by(db, [station.id for station, _ in stations])
        return [
            DifferentStation(
                station_id=station.id,
                name=station.name,
                site=site,
                online=is_online(station),
                different=[one for one in _compare(wanted, said[station.id]) if one.same is False],
            )
            for station, site in stations
        ]


@router.get(
    "/stations/{station_id}/settings",
    operation_id="listStationSettings",
    summary="What the settings of a station should be, and what they are",
    responses=problems(401, 404, 422),
)
async def list_station_settings(
    tenant: InOrganisation, station_id: UUID
) -> list[StationSettingOut]:
    async with tenant.as_anyone() as db:
        station = await find_station(db, tenant.id, station_id)
        if not station.vendor or not station.model:
            return []
        wanted = await _wanted(db, tenant.id, station.vendor, station.model)
        return _compare(wanted, (await _said_by(db, [station_id]))[station_id])


@router.post(
    "/station-settings/set-back",
    status_code=202,
    operation_id="setStationSettingsBack",
    summary="Have settings set back to what they should be (owners and operators)",
    description="Only those that are different. A station that isn't connected now gets it once it "
    "is.",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_station_settings_back(tenant: InOrganisation, body: SetBack) -> SetBackOut:
    async with tenant.may("network.manage") as db:
        # Gateways that are writing down what stations said come first, or both could wait for
        # each other.
        wanted = await _wanted(db, tenant.id, body.vendor, body.model, lock=True)
        if body.name is not None:
            wanted = {name: value for name, value in wanted.items() if name == body.name}
        of_model = _is_model(tenant.id, body.vendor, body.model)
        different = await _different_values(db, of_model, wanted)
        stations = select(Station.id).where(*of_model)
        name = body.model
        if body.station_id:
            name = (await find_station(db, tenant.id, body.station_id)).name
            stations = stations.where(Station.id == body.station_id)
        asked = (
            await db.scalars(
                update(StationSetting)
                .where(StationSetting.station_id.in_(stations), _is_one_of(different))
                .values(asked_at=func.now(), answer=None)
                .returning(StationSetting.name)
                .execution_options(synchronize_session=False)
            )
        ).all()
        if not asked:
            raise Problem(409, "nothing_to_set_back", "All of these are as they should be.")
        tenant.record(db, "settings.set_back", name=name, count=str(len(asked)))
        await tell_gateways(db, tenant.id, body.station_id)
        return SetBackOut(settings=len(asked))


type Is = tuple[ColumnElement[bool], ...]


def _is_model(organisation_id: UUID, vendor: str, model: str) -> Is:
    return (
        Station.organisation_id == organisation_id,
        Station.vendor == vendor,
        Station.model == model,
    )


async def _wanted(
    db: AsyncSession, organisation_id: UUID, vendor: str, model: str, *, lock: bool = False
) -> dict[str, str]:
    query = (
        select(ModelSetting.name, ModelSetting.value)
        .where(
            ModelSetting.organisation_id == organisation_id,
            ModelSetting.vendor == vendor,
            ModelSetting.model == model,
        )
        .order_by(func.lower(ModelSetting.name))
    )
    if lock:
        query = query.with_for_update()
    return {name: value for name, value in await db.execute(query)}


async def _different_values(
    db: AsyncSession, of_model: Is, wanted: dict[str, str]
) -> list[tuple[str, str]]:
    """What stations say that isn't what they should. There are far fewer values than stations."""
    rows = await db.execute(
        select(StationSetting.name, StationSetting.value)
        .join(Station, Station.id == StationSetting.station_id)
        .where(*of_model, StationSetting.name.in_(wanted), StationSetting.value.is_not(None))
        .distinct()
    )
    return [
        (name, value) for name, value in rows if value is not None and not same(value, wanted[name])
    ]


def _is_one_of(values: list[tuple[str, str]]) -> ColumnElement[bool]:
    if not values:
        return false()
    return tuple_(StationSetting.name, StationSetting.value).in_(values)


async def _said_by(db: AsyncSession, stations: list[UUID]) -> dict[UUID, dict[str, StationSetting]]:
    said: dict[UUID, dict[str, StationSetting]] = defaultdict(dict)
    for one in await db.scalars(
        select(StationSetting).where(StationSetting.station_id.in_(stations))
    ):
        said[one.station_id][one.name] = one
    return said


def _compare(wanted: dict[str, str], said: dict[str, StationSetting]) -> list[StationSettingOut]:
    settings = []
    for name, value in wanted.items():
        one = said.get(name)
        has = one.value if one else None
        settings.append(
            StationSettingOut(
                name=name,
                wanted=value,
                said=has,
                known=one.known if one else None,
                same=None if has is None else same(has, value),
                read_at=one.read_at if one else None,
                asked_at=one.asked_at if one else None,
                answer=one.answer if one else None,
            )
        )
    return settings


async def _describe(
    db: AsyncSession, organisation_id: UUID, only: tuple[str, str] | None = None
) -> list[ModelSettingsOut]:
    of_model = (
        _is_model(organisation_id, *only)
        if only
        else (
            Station.organisation_id == organisation_id,
            Station.vendor.is_not(None),
            Station.model.is_not(None),
        )
    )
    models: dict[tuple[str, str], ModelSettingsOut] = {}
    for vendor, model, version, count in await db.execute(
        select(Station.vendor, Station.model, Station.ocpp_version, func.count())
        .where(*of_model)
        .group_by(Station.vendor, Station.model, Station.ocpp_version)
        .order_by(Station.vendor, Station.model, Station.ocpp_version)
    ):
        if not vendor or not model:
            continue
        about = models.setdefault(
            (vendor, model),
            ModelSettingsOut(vendor=vendor, model=model, stations=0, ocpp_versions=[], settings=[]),
        )
        about.stations += count
        if version:
            about.ocpp_versions.append(version)

    said: dict[tuple[str, str, str], list[tuple[bool, str | None, int]]] = defaultdict(list)
    for vendor, model, name, known, value, count in await db.execute(
        select(
            Station.vendor,
            Station.model,
            StationSetting.name,
            StationSetting.known,
            StationSetting.value,
            func.count(),
        )
        .join(Station, Station.id == StationSetting.station_id)
        .where(*of_model)
        .group_by(
            Station.vendor,
            Station.model,
            StationSetting.name,
            StationSetting.known,
            StationSetting.value,
        )
        .order_by(func.count().desc(), StationSetting.value)
    ):
        if vendor and model:
            said[vendor, model, name].append((known, value, count))

    of_wanted = [ModelSetting.organisation_id == organisation_id]
    if only:
        of_wanted += [ModelSetting.vendor == only[0], ModelSetting.model == only[1]]
    for wanted in await db.scalars(
        select(ModelSetting).where(*of_wanted).order_by(func.lower(ModelSetting.name))
    ):
        # Its stations may all be gone, or say another name since an update.
        if of := models.get((wanted.vendor, wanted.model)):
            values = said[wanted.vendor, wanted.model, wanted.name]
            of.settings.append(_count(wanted, values, of.stations))
    return list(models.values())


def _count(
    wanted: ModelSetting, said: list[tuple[bool, str | None, int]], stations: int
) -> ModelSettingOut:
    as_wanted = unknown = 0
    others = []
    for known, value, count in said:
        if not known:
            unknown += count
        elif value is not None and same(value, wanted.value):
            as_wanted += count
        else:
            others.append(SaidValue(value=value, stations=count))
    return ModelSettingOut(
        name=wanted.name,
        value=wanted.value,
        as_wanted=as_wanted,
        different=sum(one.stations for one in others if one.value is not None),
        unknown=unknown,
        not_read=max(stations - sum(count for _, _, count in said), 0),
        others=others[:5],
    )
