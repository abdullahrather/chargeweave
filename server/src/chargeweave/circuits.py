"""The circuits of a site, and the stations that hang on them.

A circuit has a fuse, which trips when one of its three phases carries too much. So everything here
is in amps per phase. A site can have several circuits side by side, and circuits below others.
"""

import hmac
from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import ForeignKeyViolation
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.balancing import balance_soon
from chargeweave.building import KEPT, Measured, counts_as, highest_lately, last_measured
from chargeweave.database import Database
from chargeweave.inventory import (
    StationOut,
    Wiring,
    describe_stations,
    find_site,
    find_station,
)
from chargeweave.models import BuildingReading, Circuit, sorted_as_read
from chargeweave.organisations import Name
from chargeweave.problems import Problem, not_found, problems
from chargeweave.security import hash_token, new_token
from chargeweave.tenancy import InOrganisation, enter

type Amps = Annotated[int, Field(ge=1, le=6300)]


class CircuitChange(BaseModel):
    name: Name
    amps: Amps = Field(description="The most that each phase may carry.")


class CircuitIn(CircuitChange):
    parent_id: UUID | None = Field(
        None, description="The circuit that feeds it. It can't be changed later."
    )


class CircuitOut(BaseModel):
    id: UUID
    parent_id: UUID | None
    name: str
    amps: int
    building_amps: int | None = Field(
        description="The most that everything but charging stations takes from each phase."
    )
    has_meter: bool = Field(description="Whether there is a key for the building's meter.")
    measured: Measured | None = Field(description="The last reading of the building's meter.")


class BuildingIn(BaseModel):
    amps: Amps | None = Field(
        description="The most that everything on this circuit takes from each phase, without the"
        " charging stations and without circuits further down. Null if there is nothing."
    )


class MeterKey(BaseModel):
    key: str = Field(description="For the meter's settings. It can't be shown again.")


type ReadAmps = Annotated[float, Field(ge=-6300, le=6300, allow_inf_nan=False)]


class MeasurementIn(BaseModel):
    amps: list[ReadAmps] = Field(
        min_length=3,
        max_length=3,
        description="What the building takes from L1, L2 and L3 right now, without the charging"
        " stations and without circuits further down. Less than 0 when it feeds power back.",
    )


_key = HTTPBearer(
    auto_error=False, scheme_name="MeterKey", description="The key of the building's meter."
)
router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Circuits"])


@router.get(
    "/sites/{site_id}/circuits",
    operation_id="listCircuits",
    summary="A site's circuits",
    responses=problems(401, 404, 422),
)
async def list_circuits(tenant: InOrganisation, site_id: UUID) -> list[CircuitOut]:
    async with tenant.as_member() as (db, _):
        await find_site(db, tenant.id, site_id)
        circuits = await db.scalars(
            select(Circuit)
            .where(Circuit.organisation_id == tenant.id, Circuit.site_id == site_id)
            .order_by(sorted_as_read(Circuit.name), Circuit.id)
        )
        return await _describe(db, circuits.all())


@router.post(
    "/sites/{site_id}/circuits",
    status_code=201,
    operation_id="addCircuit",
    summary="Add a circuit (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def add_circuit(tenant: InOrganisation, site_id: UUID, body: CircuitIn) -> CircuitOut:
    async with tenant.as_operator() as db:
        site = await find_site(db, tenant.id, site_id)
        circuit = Circuit(organisation_id=tenant.id, site_id=site_id, **body.model_dump())
        db.add(circuit)
        tenant.record(db, "circuit.added", name=body.name, amps=str(body.amps), site=site.name)
        try:
            await db.flush()
        except IntegrityError as error:  # the site or the parent isn't there any more
            raise not_found() from error
        [described] = await _describe(db, [circuit])
        return described


@router.patch(
    "/circuits/{circuit_id}",
    operation_id="changeCircuit",
    summary="Change a circuit's name and limit (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def change_circuit(
    tenant: InOrganisation, circuit_id: UUID, body: CircuitChange
) -> CircuitOut:
    async with tenant.as_operator() as db:
        circuit = await _circuit(db, tenant.id, circuit_id)
        circuit.name, circuit.amps = body.name, body.amps
        if db.is_modified(circuit):
            tenant.record(db, "circuit.changed", name=body.name, amps=str(body.amps))
            await balance_soon(db, tenant.id, circuit.site_id)
        [described] = await _describe(db, [circuit])
        return described


@router.delete(
    "/circuits/{circuit_id}",
    status_code=204,
    operation_id="deleteCircuit",
    summary="Delete a circuit that nothing hangs on (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_circuit(tenant: InOrganisation, circuit_id: UUID) -> None:
    async with tenant.as_operator() as db:
        circuit = await _circuit(db, tenant.id, circuit_id)
        tenant.record(db, "circuit.deleted", name=circuit.name)
        await db.delete(circuit)
        try:
            await db.flush()
        except IntegrityError as error:
            raise Problem(
                409, "circuit_in_use", "Take the stations and circuits off it first."
            ) from error


@router.put(
    "/circuits/{circuit_id}/building",
    operation_id="setBuilding",
    summary="Say what else a circuit feeds besides charging stations (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_building(tenant: InOrganisation, circuit_id: UUID, body: BuildingIn) -> CircuitOut:
    async with tenant.as_operator() as db:
        circuit = await _circuit(db, tenant.id, circuit_id)
        circuit.building_amps = body.amps
        if db.is_modified(circuit):
            if body.amps is None:
                circuit.meter_key_hash = None
                await db.execute(
                    delete(BuildingReading).where(BuildingReading.circuit_id == circuit_id)
                )
                tenant.record(db, "building.removed", name=circuit.name)
            else:
                tenant.record(db, "building.changed", name=circuit.name, amps=str(body.amps))
            await balance_soon(db, tenant.id, circuit.site_id)
        [described] = await _describe(db, [circuit])
        return described


@router.post(
    "/circuits/{circuit_id}/meter-key",
    operation_id="replaceMeterKey",
    summary="Make a key for the building's meter; the last one stops working"
    " (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def replace_meter_key(tenant: InOrganisation, circuit_id: UUID) -> MeterKey:
    async with tenant.as_operator() as db:
        circuit = await _circuit(db, tenant.id, circuit_id)
        if circuit.building_amps is None:
            raise Problem(409, "no_building", "Say first what the building takes at most.")
        key, circuit.meter_key_hash = new_token()
        tenant.record(db, "building.key_replaced", name=circuit.name)
    return MeterKey(key=key)


async def _measured_circuit(
    organisation_id: UUID,
    circuit_id: UUID,
    sessions: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_key)],
) -> Circuit:
    """The circuit in the address, if the key is the one of its meter."""
    async with sessions.begin() as db:
        await enter(db, organisation_id)
        circuit = await db.scalar(
            select(Circuit).where(
                Circuit.organisation_id == organisation_id, Circuit.id == circuit_id
            )
        )
    # As with stations, the server makes the keys, so a fast hash is enough.
    given = hash_token(credentials.credentials) if credentials else b""
    if circuit is None or not hmac.compare_digest(circuit.meter_key_hash or b"-", given):
        raise Problem(401, "unauthenticated", "The key isn't right.")
    return circuit


@router.post(
    "/circuits/{circuit_id}/measurements",
    status_code=204,
    operation_id="measureBuilding",
    summary="Report what the building takes (its meter, every 10 to 60 seconds)",
    responses=problems(401, 422),
)
async def measure_building(
    body: MeasurementIn,
    sessions: Database,
    circuit: Annotated[Circuit, Depends(_measured_circuit)],
) -> None:
    reading = BuildingReading
    async with sessions.begin() as db:
        await enter(db, circuit.organisation_id)
        before = (await highest_lately(db, [circuit.id])).get(circuit.id)
        db.add(
            reading(
                organisation_id=circuit.organisation_id,
                circuit_id=circuit.id,
                amps=[Decimal(str(amps)) for amps in body.amps],
            )
        )
        await db.execute(
            delete(reading).where(reading.circuit_id == circuit.id, reading.at < func.now() - KEPT)
        )
        now = [counts_as(amps) for amps in body.amps]
        # When it takes less, that shows at the next look at all sites.
        if before is None or any(more > less for more, less in zip(now, before, strict=True)):
            await balance_soon(db, circuit.organisation_id, circuit.site_id)


class WiringIn(BaseModel):
    wiring: Wiring | None = Field(description="Null takes the station off its circuit.")


@router.put(
    "/stations/{station_id}/wiring",
    operation_id="wireStation",
    summary="Say which circuit a station hangs on (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def wire_station(tenant: InOrganisation, station_id: UUID, body: WiringIn) -> StationOut:
    async with tenant.as_operator() as db:
        station = await find_station(db, tenant.id, station_id)
        wiring = body.wiring
        station.circuit_id = wiring.circuit_id if wiring else None
        station.amps = wiring.amps if wiring else None
        station.phases = wiring.phases if wiring else None
        if db.is_modified(station):
            tenant.record(db, "station.wired" if wiring else "station.unwired", name=station.name)
        try:
            await db.flush()
        except IntegrityError as error:
            if isinstance(error.orig, ForeignKeyViolation):  # there is none at the station's site
                raise not_found() from error
            raise
        await balance_soon(db, tenant.id, station.site_id, rewired=True)
        [described] = await describe_stations(db, tenant.id, [station])
        return described


async def _circuit(db: AsyncSession, organisation_id: UUID, circuit_id: UUID) -> Circuit:
    circuit = await db.scalar(
        select(Circuit).where(Circuit.organisation_id == organisation_id, Circuit.id == circuit_id)
    )
    if circuit is None:
        raise not_found()
    return circuit


async def _describe(db: AsyncSession, circuits: Sequence[Circuit]) -> list[CircuitOut]:
    measured = await last_measured(db, [circuit.id for circuit in circuits])
    return [
        CircuitOut(
            id=circuit.id,
            parent_id=circuit.parent_id,
            name=circuit.name,
            amps=circuit.amps,
            building_amps=circuit.building_amps,
            has_meter=circuit.meter_key_hash is not None,
            measured=measured.get(circuit.id),
        )
        for circuit in circuits
    ]
