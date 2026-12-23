"""The circuits of a site, and the stations that hang on them.

A circuit has a fuse, which trips when one of its three phases carries too much. So everything here
is in amps per phase. A site can have several circuits side by side, and circuits below others.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from psycopg.errors import ForeignKeyViolation
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.balancing import balance_soon
from chargeweave.inventory import (
    StationOut,
    Wiring,
    describe_stations,
    find_site,
    find_station,
)
from chargeweave.models import Circuit, sorted_as_read
from chargeweave.organisations import Name
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation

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
        return [_out(circuit) for circuit in circuits]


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
        return _out(circuit)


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
        return _out(circuit)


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
        await balance_soon(db, tenant.id, station.site_id)
        [described] = await describe_stations(db, tenant.id, [station])
        return described


async def _circuit(db: AsyncSession, organisation_id: UUID, circuit_id: UUID) -> Circuit:
    circuit = await db.scalar(
        select(Circuit).where(Circuit.organisation_id == organisation_id, Circuit.id == circuit_id)
    )
    if circuit is None:
        raise not_found()
    return circuit


def _out(circuit: Circuit) -> CircuitOut:
    return CircuitOut.model_validate(circuit, from_attributes=True)
