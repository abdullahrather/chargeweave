"""The vehicles of a fleet. Cards belong to them, and so sessions do."""

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Select, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import announce, plan_soon
from chargeweave.charging import GOES_ON
from chargeweave.inventory import find_site
from chargeweave.models import Card, ChargingSession, Site, Station, Vehicle, sorted_as_read
from chargeweave.organisations import Name
from chargeweave.prices import MARKET
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import Action, InOrganisation, Tenant
from chargeweave.timetables import Timetable

Plate = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=20),
]


class VehicleIn(BaseModel):
    name: Name
    plate: Plate | None = None
    battery_kwh: Annotated[int, Field(ge=1, le=2000)] | None = Field(
        None, description="What its battery holds."
    )
    site_id: UUID | None = Field(None, description="Where it usually charges.")
    keeps_percent: Annotated[int, Field(ge=10, le=90)] | None = Field(
        None,
        description="It may give something back to the site while electricity is dear, as long as"
        " its battery is at least so full. That needs the size of the battery, a station and a car"
        " that can, and a time when it leaves. Null: it never does.",
    )


class TimetableIn(BaseModel):
    timetable: Timetable | None = Field(description="Null: it has none.")


class VehicleCard(BaseModel):
    id: UUID
    label: str


class VehicleCharging(BaseModel):
    session_id: UUID
    station_id: UUID
    station: str = Field(description="The station's name.")
    soc: float | None = Field(description="How full its battery is, in percent.")


class VehicleOut(BaseModel):
    id: UUID
    name: str
    plate: str | None
    battery_kwh: int | None
    keeps_percent: int | None = Field(
        description="It may give something back as long as its battery is so full. Null: never."
    )
    site_id: UUID | None
    site: str | None = Field(description="The name of the site where it usually charges.")
    cards: list[VehicleCard]
    timetable: Timetable | None
    leaves_at: datetime | None = Field(description="By the timetable, within the next week.")
    charging: VehicleCharging | None = Field(description="Null while it doesn't charge.")


router = APIRouter(prefix="/organisations/{organisation_id}/vehicles", tags=["Vehicles"])


@router.get(
    "",
    operation_id="listVehicles",
    summary="All vehicles, or those of one site",
    responses=problems(401, 404, 422),
)
async def list_vehicles(tenant: InOrganisation, site_id: UUID | None = None) -> list[VehicleOut]:
    query = _vehicles(tenant.id).order_by(sorted_as_read(Vehicle.name))
    if site_id:
        query = query.where(Vehicle.site_id == site_id)
    async with tenant.may("business.see") as db:
        return await _describe(db, tenant.id, query)


@router.post(
    "",
    status_code=201,
    operation_id="addVehicle",
    summary="Add a vehicle (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_vehicle(tenant: InOrganisation, body: VehicleIn) -> VehicleOut:
    async with tenant.may("fleet.manage") as db:
        vehicle = Vehicle(organisation_id=tenant.id)
        db.add(vehicle)
        tenant.record(db, "vehicle.added", name=body.name)
        return await _save(db, tenant, vehicle, body)


@router.get(
    "/{vehicle_id}",
    operation_id="getVehicle",
    summary="One vehicle",
    responses=problems(401, 404, 422),
)
async def get_vehicle(tenant: InOrganisation, vehicle_id: UUID) -> VehicleOut:
    async with tenant.may("business.see") as db:
        return await _one(db, tenant.id, vehicle_id)


@router.put(
    "/{vehicle_id}",
    operation_id="changeVehicle",
    summary="Change a vehicle (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_vehicle(tenant: InOrganisation, vehicle_id: UUID, body: VehicleIn) -> VehicleOut:
    async with tenant.may("fleet.manage") as db:
        vehicle = await find_vehicle(db, tenant.id, vehicle_id)
        if any(getattr(vehicle, name) != value for name, value in body.model_dump().items()):
            tenant.record(db, "vehicle.changed", before=vehicle.name, after=body.name)
        if body.battery_kwh is None and vehicle.timetable and vehicle.timetable["percent"]:
            raise _no_battery_size()
        await _tell(db, tenant.id, vehicle)
        return await _save(db, tenant, vehicle, body)


@router.put(
    "/{vehicle_id}/timetable",
    operation_id="setTimetable",
    summary="Say when a vehicle leaves and what it needs by then (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_timetable(tenant: InOrganisation, vehicle_id: UUID, body: TimetableIn) -> VehicleOut:
    table = body.timetable
    async with tenant.may("fleet.manage") as db:
        vehicle = await find_vehicle(db, tenant.id, vehicle_id)
        if table:
            if table.percent and vehicle.battery_kwh is None:
                raise _no_battery_size()
            today = datetime.now(MARKET).date()
            table.exceptions = [one for one in table.exceptions if one.day >= today]
        new = table.model_dump(mode="json") if table else None
        if new != vehicle.timetable:
            action: Action = "timetable.changed" if new else "timetable.removed"
            tenant.record(db, action, name=vehicle.name)
            vehicle.timetable = new
            await _tell(db, tenant.id, vehicle)
        await db.flush()
        return await _one(db, tenant.id, vehicle_id)


@router.delete(
    "/{vehicle_id}",
    status_code=204,
    operation_id="deleteVehicle",
    summary="Delete a vehicle (owners and operators)",
    description="Its cards and its charging sessions stay, without a vehicle.",
    responses=problems(401, 403, 404, 422),
)
async def delete_vehicle(tenant: InOrganisation, vehicle_id: UUID) -> None:
    async with tenant.may("fleet.manage") as db:
        vehicle = await find_vehicle(db, tenant.id, vehicle_id)
        tenant.record(db, "vehicle.deleted", name=vehicle.name)
        await db.delete(vehicle)


async def find_vehicle(db: AsyncSession, organisation_id: UUID, vehicle_id: UUID) -> Vehicle:
    vehicle = await db.scalar(
        select(Vehicle).where(Vehicle.organisation_id == organisation_id, Vehicle.id == vehicle_id)
    )
    if vehicle is None:
        raise not_found()
    return vehicle


async def card_moved(db: AsyncSession, card: Card) -> None:
    """The car that charges with the card right now is the card's new vehicle. Past ones stay."""
    stations = await db.scalars(
        update(ChargingSession)
        .where(
            ChargingSession.organisation_id == card.organisation_id,
            ChargingSession.card_number == card.number,
            GOES_ON,
        )
        .values(vehicle_id=card.vehicle_id)
        .returning(ChargingSession.station_id)
        .execution_options(synchronize_session=False)
    )
    await _something_new_at(db, card.organisation_id, stations)


async def _tell(db: AsyncSession, organisation_id: UUID, vehicle: Vehicle) -> None:
    """Where it charges right now, there may be a new plan for it."""
    stations = await db.scalars(
        select(ChargingSession.station_id).where(
            ChargingSession.organisation_id == organisation_id,
            ChargingSession.vehicle_id == vehicle.id,
            GOES_ON,
        )
    )
    await _something_new_at(db, organisation_id, stations)


async def _something_new_at(
    db: AsyncSession, organisation_id: UUID, stations: Iterable[UUID]
) -> None:
    ids = set(stations)
    await announce(db, {(organisation_id, station) for station in ids})
    for site in await db.scalars(select(Station.site_id).where(Station.id.in_(ids)).distinct()):
        await plan_soon(db, organisation_id, site)


def _no_battery_size() -> Problem:
    return Problem(409, "battery_size_unknown", "A percentage needs the size of the battery.")


async def _save(db: AsyncSession, tenant: Tenant, vehicle: Vehicle, body: VehicleIn) -> VehicleOut:
    if body.battery_kwh is None and body.keeps_percent:
        raise _no_battery_size()
    if body.site_id:
        with db.no_autoflush:
            await find_site(db, tenant.id, body.site_id)
    for name, value in body.model_dump().items():
        setattr(vehicle, name, value)
    try:
        await db.flush()
    except IntegrityError as error:
        if isinstance(error.orig, ForeignKeyViolation):  # the site was deleted just now
            raise not_found() from error
        if (
            isinstance(error.orig, UniqueViolation)
            and error.orig.diag.constraint_name == "vehicles_organisation_id_plate_key"
        ):
            raise Problem(409, "plate_known", "Another vehicle has this plate.") from error
        raise Problem(409, "vehicle_known", "Another vehicle has this name.") from error
    return await _one(db, tenant.id, vehicle.id)


def _vehicles(organisation_id: UUID) -> Select[Vehicle, str | None]:
    return (
        select(Vehicle, Site.name)
        .outerjoin(Site, Site.id == Vehicle.site_id)
        .where(Vehicle.organisation_id == organisation_id)
    )


async def _one(db: AsyncSession, organisation_id: UUID, vehicle_id: UUID) -> VehicleOut:
    query = _vehicles(organisation_id).where(Vehicle.id == vehicle_id)
    found = await _describe(db, organisation_id, query)
    if not found:
        raise not_found()
    return found[0]


async def _describe(
    db: AsyncSession, organisation_id: UUID, query: Select[Vehicle, str | None]
) -> list[VehicleOut]:
    rows = (await db.execute(query)).all()
    ids = [vehicle.id for vehicle, _ in rows]
    cards: dict[UUID | None, list[VehicleCard]] = {}
    for card in await db.scalars(
        select(Card)
        .where(Card.organisation_id == organisation_id, Card.vehicle_id.in_(ids))
        .order_by(sorted_as_read(Card.label), Card.id)
    ):
        cards.setdefault(card.vehicle_id, []).append(VehicleCard(id=card.id, label=card.label))
    # Of two at once, the newer one: someone may have lent the card.
    charging = {
        row.vehicle_id: VehicleCharging.model_validate(row, from_attributes=True)
        for row in await db.execute(
            select(
                ChargingSession.vehicle_id,
                ChargingSession.id.label("session_id"),
                ChargingSession.station_id,
                Station.name.label("station"),
                ChargingSession.soc,
            )
            .join(Station, Station.id == ChargingSession.station_id)
            .where(
                ChargingSession.organisation_id == organisation_id,
                ChargingSession.vehicle_id.in_(ids),
                GOES_ON,
            )
            .order_by(ChargingSession.started_at, ChargingSession.id)
        )
    }
    now = datetime.now(UTC)
    tables = {
        vehicle.id: Timetable.model_validate(vehicle.timetable)
        for vehicle, _ in rows
        if vehicle.timetable
    }
    return [
        VehicleOut(
            id=vehicle.id,
            name=vehicle.name,
            plate=vehicle.plate,
            battery_kwh=vehicle.battery_kwh,
            keeps_percent=vehicle.keeps_percent,
            site_id=vehicle.site_id,
            site=site,
            cards=cards.get(vehicle.id, []),
            timetable=(table := tables.get(vehicle.id)),
            leaves_at=table.next_departure(now) if table else None,
            charging=charging.get(vehicle.id),
        )
        for vehicle, site in rows
    ]
