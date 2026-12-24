"""Batteries that stay at a site: when to fill them, and when to use what is in them.

A battery's controller reports every few seconds and is told what to do until it reports again.
waiting.py plans that with the cars. balancing.py then says how much of it the circuits bear.
Cars come first, and what a battery gives never counts as room for them.
"""

import math
from collections.abc import Hashable, Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.changes import balance_soon, plan_soon
from chargeweave.database import Database
from chargeweave.inventory import find_circuit, find_site
from chargeweave.models import Battery, Circuit
from chargeweave.optimising import VOLTS
from chargeweave.planning import ALL, Point, room_for_battery
from chargeweave.problems import Problem, problems
from chargeweave.security import hash_token, new_token
from chargeweave.sharing import Circuit as Fuse
from chargeweave.sharing import Load
from chargeweave.tenancy import InOrganisation

# What it is told is good for so long. Then it has to stop.
TOLD = timedelta(seconds=60)
# And what load management allows for so long, in case it doesn't look again.
ALLOWED = timedelta(minutes=5)
# It may be so slow to stop.
SLOW = timedelta(seconds=30)
# One that hasn't reported for so long isn't planned.
SILENT = timedelta(minutes=5)
# One amp on all three phases.
WATTS = 3 * VOLTS


class BatterySize(BaseModel):
    """It hangs on this circuit itself, and the meter of the building there doesn't count it."""

    kwh: Annotated[int, Field(ge=1, le=100_000)] = Field(description="How much it holds.")
    kw: Annotated[int, Field(ge=1, le=4_000)] = Field(
        description="The most power that it takes or gives, on all three phases."
    )


class BatteryIn(BaseModel):
    battery: BatterySize | None = Field(description="Null if there is none.")


class BatteryOut(BatterySize):
    circuit_id: UUID
    has_key: bool = Field(description="Whether there is a key for its controller.")
    percent: float | None = Field(description="How full it is, if it ever reported.")
    watts: int | None = Field(description="What it takes. Below zero when it gives power.")
    reported_at: datetime | None


class BatteryKey(BaseModel):
    key: str = Field(description="For the controller's settings. It can't be shown again.")


class ReportIn(BaseModel):
    percent: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)] = Field(
        description="How full it is."
    )
    watts: Annotated[int, Field(ge=-4_000_000, le=4_000_000)] = Field(
        description="What it takes right now. Below zero when it gives power."
    )


class Order(BaseModel):
    watts: int = Field(
        description="The most that it may take from now on, or give if below zero. When it gives"
        " more than the site uses, it should give less, so that nothing is fed into the grid."
    )
    seconds: int = Field(description="After so long without a new answer it has to stop.")


_key = HTTPBearer(
    auto_error=False, scheme_name="BatteryKey", description="The key of the battery's controller."
)
router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Circuits"])


@router.get(
    "/sites/{site_id}/batteries",
    operation_id="listBatteries",
    summary="The batteries at a site",
    responses=problems(401, 404, 422),
)
async def list_batteries(tenant: InOrganisation, site_id: UUID) -> list[BatteryOut]:
    async with tenant.as_anyone() as db:
        await find_site(db, tenant.id, site_id)
        return [_describe(battery) for battery in await batteries_at(db, tenant.id, site_id)]


@router.put(
    "/circuits/{circuit_id}/battery",
    status_code=204,
    operation_id="setBattery",
    summary="Say what battery hangs on a circuit, if any (owners and operators)",
    responses=problems(401, 403, 404, 422),
)
async def set_battery(tenant: InOrganisation, circuit_id: UUID, body: BatteryIn) -> None:
    async with tenant.may("network.manage") as db:
        circuit = await find_circuit(db, tenant.id, circuit_id)
        battery, size = await db.get(Battery, circuit_id), body.battery
        if size is None:
            if battery:
                await db.delete(battery)
                tenant.record(db, "battery.removed", name=circuit.name)
                await balance_soon(db, tenant.id, circuit.site_id)
            return
        if battery is None:
            battery = Battery(circuit_id=circuit_id, organisation_id=tenant.id)
            db.add(battery)
        battery.kwh, battery.kw = size.kwh, size.kw
        if db.is_modified(battery):
            tenant.record(
                db, "battery.changed", name=circuit.name, kwh=str(size.kwh), kw=str(size.kw)
            )
            await plan_soon(db, tenant.id, circuit.site_id)


@router.post(
    "/circuits/{circuit_id}/battery/key",
    operation_id="replaceBatteryKey",
    summary="Make a key for the battery's controller; the last one stops working"
    " (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def replace_battery_key(tenant: InOrganisation, circuit_id: UUID) -> BatteryKey:
    async with tenant.may("network.manage") as db:
        circuit = await find_circuit(db, tenant.id, circuit_id)
        battery = await db.get(Battery, circuit_id)
        if battery is None:
            raise Problem(409, "no_battery", "Say first what battery there is.")
        key, battery.key_hash = new_token()
        tenant.record(db, "battery.key_replaced", name=circuit.name)
    return BatteryKey(key=key)


@router.post(
    "/circuits/{circuit_id}/battery/reports",
    operation_id="reportBattery",
    summary="Say how the battery is, and hear what it should do (its controller, every 10 seconds)",
    responses=problems(401, 422),
)
async def report_battery(
    organisation_id: UUID,
    circuit_id: UUID,
    body: ReportIn,
    sessions: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_key)],
) -> Order:
    wrong = Problem(401, "unauthenticated", "The key isn't right.")
    if credentials is None:
        raise wrong
    async with sessions.begin() as db:
        watts = await db.scalar(
            text(
                "SELECT hear_battery(:organisation, :circuit, :key_hash,"
                " CAST(:percent AS numeric), :watts, :told)"
            ),
            {
                "organisation": organisation_id,
                "circuit": circuit_id,
                "key_hash": hash_token(credentials.credentials),
                "percent": body.percent,
                "watts": body.watts,
                "told": TOLD,
            },
        )
    if watts is None:
        raise wrong
    return Order(watts=watts, seconds=int(TOLD.total_seconds()))


def _describe(battery: Battery) -> BatteryOut:
    return BatteryOut(
        circuit_id=battery.circuit_id,
        kwh=battery.kwh,
        kw=battery.kw,
        has_key=battery.key_hash is not None,
        percent=None if battery.percent is None else float(battery.percent),
        watts=battery.watts,
        reported_at=battery.reported_at,
    )


async def batteries_at(
    db: AsyncSession, organisation_id: UUID, site_id: UUID, *, lock: bool = False
) -> Sequence[Battery]:
    query = (
        select(Battery)
        .join(Circuit, Circuit.id == Battery.circuit_id)
        .where(Battery.organisation_id == organisation_id, Circuit.site_id == site_id)
        .order_by(Battery.circuit_id)
    )
    return (await db.scalars(query.with_for_update(of=Battery) if lock else query)).all()


def may_take(battery: Battery, now: datetime) -> Load:
    """The most that it may be taking: what it was told, and what it would be told next."""
    watts = [0]
    told = (battery.told_watts, battery.told_until), (battery.before_watts, battery.before_until)
    watts += [amount for amount, until in told if until and now < until + SLOW]
    if battery.next_until and now < battery.next_until:
        watts.append(battery.next_watts)
    return Load(battery.circuit_id, ALL, math.ceil(max(watts) / WATTS))


def allow(
    batteries: Sequence[Battery],
    fuses: Mapping[Hashable, Fuse],
    building: Iterable[Load],
    points: Mapping[tuple[UUID, int], Point],
    now: datetime,
    *,
    settled: bool,
) -> None:
    """Says how much each battery may do from now on. Unless it is `settled` what the cars may
    take, none is allowed to take more than before."""
    building = list(building)
    until = now + ALLOWED
    for battery in batteries:
        wanted = battery.planned_watts if _is_planned(battery, now) else 0
        if wanted > 0:
            others = [*building, *(may_take(b, now) for b in batteries if b is not battery)]
            left, sure = room_for_battery(
                fuses,
                others,
                points,
                battery.circuit_id,
                now.timestamp(),
                (until + TOLD + SLOW).timestamp(),
            )
            room = min(left, sure)
            if not settled:
                room = min(room, may_take(battery, now).amps)
            wanted = min(wanted, room * WATTS)
        battery.next_watts, battery.next_until = wanted, until


def _is_planned(battery: Battery, now: datetime) -> bool:
    return battery.planned_until is not None and battery.planned_until > now
