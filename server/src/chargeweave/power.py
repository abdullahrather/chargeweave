"""What the circuits of a site carry right now, and what each charging point makes of its limit."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Literal, cast
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from chargeweave.balancing import (
    AFTER_REFUSAL,
    Limits,
    current_plans,
    ignores,
    known_limits,
    running_sessions,
)
from chargeweave.batteries import WATTS, batteries_at, may_take
from chargeweave.building import PHASES, RECENT, buildings, last_measured, own_phases
from chargeweave.inventory import find_site, is_online
from chargeweave.models import ChargingPlan, ChargingSession, Circuit, Connector, Station
from chargeweave.optimising import VOLTS
from chargeweave.problems import problems
from chargeweave.sharing import LEAST
from chargeweave.tenancy import InOrganisation

type State = Literal["follows", "asked", "waits", "saves", "gives", "offline", "refuses", "ignores"]


class CircuitPower(BaseModel):
    circuit_id: UUID
    used: list[float] = Field(
        description="What L1, L2 and L3 carry, by the last readings: cars, buildings, batteries"
        " and all circuits further down."
    )
    given: list[float] = Field(
        description="What they could carry if everyone took all they may. Below `used` only when"
        " something takes more than it may."
    )


class PointPower(BaseModel):
    station_id: UUID
    evse: int
    state: State = Field(
        description="`asked`: it hasn't agreed to a limit yet. `waits`: its car gets its turn"
        " later. `saves`: its car waits for cheaper electricity. `gives`: its car gives something"
        " back. `refuses` and `ignores`: it"
        " doesn't keep limits, so it counts with all it can take."
    )
    limit: int | None = Field(
        description="The amps it may take from each phase. Null without a limit it agreed to."
    )
    in_use: bool = Field(description="Whether a car is there.")
    amps: list[float] | None = Field(
        description="What its car takes from the circuit's L1, L2 and L3. Below zero when it gives"
        " something back. Null without a car, or if the station doesn't say."
    )


class SitePower(BaseModel):
    circuits: list[CircuitPower]
    points: list[PointPower]


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Circuits"])


@router.get(
    "/sites/{site_id}/power",
    operation_id="getSitePower",
    summary="What a site's circuits carry right now",
    responses=problems(401, 404, 422),
)
async def get_site_power(tenant: InOrganisation, site_id: UUID) -> SitePower:
    async with tenant.as_anyone() as db:
        await find_site(db, tenant.id, site_id)
        now = (await db.execute(select(func.now()))).scalar_one()
        circuits = (
            await db.scalars(
                select(Circuit)
                .where(Circuit.organisation_id == tenant.id, Circuit.site_id == site_id)
                .order_by(Circuit.id)
            )
        ).all()
        stations = (
            await db.scalars(
                select(Station)
                .where(
                    Station.organisation_id == tenant.id,
                    Station.site_id == site_id,
                    Station.circuit_id.is_not(None),
                )
                .order_by(Station.id)
            )
        ).all()
        ids = [station.id for station in stations]
        limits = await known_limits(db, ids)
        sessions = await running_sessions(db, ids)
        plans = await current_plans(db, [session.id for session in sessions.values()], now)
        evses: defaultdict[UUID, set[int]] = defaultdict(set)
        connectors = select(Connector.station_id, Connector.evse).where(
            Connector.station_id.in_(ids), Connector.evse > 0
        )
        for station_id, evse in [*(await db.execute(connectors)), *limits]:
            evses[station_id].add(evse)

        fed_by = {circuit.id: circuit.parent_id for circuit in circuits}
        used, given = _nothing(fed_by), _nothing(fed_by)
        points = []
        for station in stations:
            assert station.circuit_id and station.amps  # noqa: S101  # the table wants both
            for evse in sorted(evses[station.id] or {1}):
                place = (station.id, evse)
                known, session = limits.get(place, {}), sessions.get(place)
                plan = plans.get(session.id) if session else None
                point = _point(station, evse, known, session, plan, now)
                points.append(point)
                _add(used, fed_by, station.circuit_id, point.amps or [0, 0, 0])
                keeps = point.limit is not None and point.state not in {"refuses", "ignores"}
                most = point.limit if keeps and point.limit is not None else station.amps
                may = [most if phase in own_phases(station) else 0 for phase in PHASES]
                _add(given, fed_by, station.circuit_id, may)
        measured = await last_measured(db, fed_by)
        for load in (await buildings(db, circuits)).now:
            for phase in load.phases:
                here = [load.amps if phase == each else 0 for each in PHASES]
                _add(given, fed_by, cast(UUID, load.circuit), here)
        for circuit in circuits:
            if circuit.building_amps and circuit.id in measured:
                _add(used, fed_by, circuit.id, measured[circuit.id].amps)
        for battery in await batteries_at(db, tenant.id, site_id):
            _add(given, fed_by, battery.circuit_id, [may_take(battery, now).amps] * 3)
            if battery.reported_at and now - battery.reported_at < RECENT:
                _add(used, fed_by, battery.circuit_id, [(battery.watts or 0) / WATTS] * 3)
        return SitePower(
            circuits=[
                CircuitPower(circuit_id=id, used=[round(a, 1) for a in used[id]], given=given[id])
                for id in fed_by
            ],
            points=points,
        )


def _nothing(circuits: Iterable[UUID]) -> dict[UUID, list[float]]:
    return {id: [0, 0, 0] for id in circuits}


def _add(
    total: dict[UUID, list[float]],
    fed_by: Mapping[UUID, UUID | None],
    circuit: UUID,
    amps: Sequence[float],
) -> None:
    """To the circuit, and to all that feed it."""
    at: UUID | None = circuit
    while at is not None:
        total[at] = [before + more for before, more in zip(total[at], amps, strict=True)]
        at = fed_by[at]


def _point(
    station: Station,
    evse: int,
    limits: Limits,
    session: ChargingSession | None,
    plan: ChargingPlan | None,
    now: datetime,
) -> PointPower:
    limit = limits.get("now")
    if not (limit and limit.until and limit.until > now):
        limit = limits.get("fallback")
    amps = None if limit is None else limit.amps
    refused = any(
        one.refusal and one.answered_at and now - one.answered_at < AFTER_REFUSAL
        for one in limits.values()
    )
    state: State = "follows"
    if session and ignores(session, limits):
        state = "ignores"
    elif refused:
        state = "refuses"
    elif not is_online(station):
        state = "offline"
    elif amps is None:
        state = "asked"
    elif session and session.returned_w:
        state = "gives"
    elif session and amps < LEAST:
        state = "saves" if plan and plan.amps == 0 else "waits"
    taken = None
    if session and session.amps:
        own = dict(zip(own_phases(station), session.amps, strict=False))
        taken = [float(own.get(phase, 0)) for phase in PHASES]
    if session and session.returned_w:
        shown = [phase for phase in PHASES if plan and phase in plan.car_phases]
        gives = shown or own_phases(station)
        each = float(session.returned_w) / VOLTS / len(gives)
        taken = [round(-each, 1) if phase in gives else 0 for phase in PHASES]
    return PointPower(
        station_id=station.id,
        evse=evse,
        state=state,
        limit=amps,
        in_use=session is not None,
        amps=taken,
    )
