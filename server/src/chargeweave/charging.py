"""Charging sessions: who sees them, and how."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import Select, case, func, select

from chargeweave.models import Card, ChargingSession, MeterReading, Station, StationCommand, User
from chargeweave.problems import not_found, problems
from chargeweave.tenancy import InOrganisation


class ChargingSessionOut(BaseModel):
    id: UUID
    station_id: UUID
    station: str = Field(description="The station's name.")
    evse: int | None
    connector: int | None
    card: str | None = Field(description="The label of the card it was started with, if known.")
    card_number: str | None = Field(
        description="Its number, if the card is not known. Only for owners and operators."
    )
    person: str | None = Field(description="Who started it on the website.")
    started_at: datetime
    ended_at: datetime | None = Field(description="Null while it goes on.")
    stop_reason: str | None = Field(description="In the words of OCPP, such as EVDisconnected.")
    energy_wh: float | None = Field(description="What the car got so far.")
    power_w: float | None = Field(description="The last reading, while it goes on.")
    soc: float | None = Field(description="How full the car's battery is, in percent.")
    doubt: Literal["end_unknown", "reports_missing"] | None = Field(
        description="end_unknown: the next car came, but the station never reported the end."
        " reports_missing: not all of the station's reports have arrived."
    )


class ReadingOut(BaseModel):
    at: datetime
    energy_wh: float | None = Field(description="What the car got up to here.")
    power_w: float | None
    soc: float | None = Field(description="How full the car's battery was, in percent.")


# More than a curve on a screen can show.
MOST_READINGS = 300

# Whatever happened there, the car is gone when the next one charges.
GOES_ON = ChargingSession.ended_at.is_(None) & ~ChargingSession.abandoned

_ENDED_AT = case(
    (
        ChargingSession.abandoned,
        func.coalesce(
            ChargingSession.ended_at, ChargingSession.measured_at, ChargingSession.started_at
        ),
    ),
    else_=ChargingSession.ended_at,
)

_DOUBT = case(
    (ChargingSession.abandoned, "end_unknown"),
    (~ChargingSession.start_reported, "reports_missing"),
    # The numbers that arrived are not one unbroken row.
    (
        ChargingSession.received != func.int4multirange(func.range_merge(ChargingSession.received)),
        "reports_missing",
    ),
)


def _sessions(organisation_id: UUID) -> Select[*tuple[Any, ...]]:
    return (
        select(
            ChargingSession.id,
            ChargingSession.station_id,
            Station.name.label("station"),
            ChargingSession.evse,
            ChargingSession.connector,
            Card.label.label("card"),
            User.name.label("person"),
            case(
                (Card.id.is_(None) & StationCommand.id.is_(None), ChargingSession.card_number)
            ).label("card_number"),
            ChargingSession.started_at,
            _ENDED_AT.label("ended_at"),
            ChargingSession.stop_reason,
            (ChargingSession.meter_wh - ChargingSession.meter_start_wh).label("energy_wh"),
            case((GOES_ON, ChargingSession.power_w)).label("power_w"),
            ChargingSession.soc,
            _DOUBT.label("doubt"),
        )
        .join(Station, Station.id == ChargingSession.station_id)
        .outerjoin(
            Card,
            (Card.organisation_id == ChargingSession.organisation_id)
            & (Card.number == ChargingSession.card_number),
        )
        .outerjoin(
            StationCommand,
            (StationCommand.station_id == ChargingSession.station_id)
            & (StationCommand.card_number == ChargingSession.card_number),
        )
        .outerjoin(User, User.id == StationCommand.asked_by)
        .where(ChargingSession.organisation_id == organisation_id)
    )


def _shown(row: Any, role: str) -> ChargingSessionOut:
    session = ChargingSessionOut.model_validate(row, from_attributes=True)
    if role == "viewer":
        session.card_number = None
    return session


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Charging"])


@router.get(
    "/charging-sessions",
    operation_id="listChargingSessions",
    summary="Charging sessions, newest first, of all stations or one",
    responses=problems(401, 404, 422),
)
async def list_charging_sessions(
    tenant: InOrganisation,
    station_id: UUID | None = None,
    ongoing: Annotated[bool, Query(description="Only those that go on right now.")] = False,
    before: Annotated[
        UUID | None, Query(description="The last session of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[ChargingSessionOut]:
    query = _sessions(tenant.id).order_by(ChargingSession.id.desc()).limit(limit)
    if station_id:
        query = query.where(ChargingSession.station_id == station_id)
    if ongoing:
        query = query.where(GOES_ON)
    if before:
        query = query.where(ChargingSession.id < before)
    async with tenant.as_member() as (db, role):
        return [_shown(row, role) for row in await db.execute(query)]


@router.get(
    "/charging-sessions/{session_id}",
    operation_id="getChargingSession",
    summary="One charging session",
    responses=problems(401, 404, 422),
)
async def get_charging_session(tenant: InOrganisation, session_id: UUID) -> ChargingSessionOut:
    async with tenant.as_member() as (db, role):
        query = _sessions(tenant.id).where(ChargingSession.id == session_id)
        row = (await db.execute(query)).one_or_none()
    if row is None:
        raise not_found()
    return _shown(row, role)


@router.get(
    "/charging-sessions/{session_id}/readings",
    operation_id="listReadings",
    summary=f"What the meter said during a session, oldest first, at most about {MOST_READINGS}",
    description="Of longer sessions, readings are left out evenly. The first and the last stay.",
    responses=problems(401, 404, 422),
)
async def list_readings(tenant: InOrganisation, session_id: UUID) -> list[ReadingOut]:
    number = func.row_number().over(order_by=MeterReading.at)
    count = func.count().over()
    all_of_them = (
        select(
            MeterReading.at,
            (MeterReading.energy_wh - ChargingSession.meter_start_wh).label("energy_wh"),
            MeterReading.power_w,
            MeterReading.soc,
            number.label("number"),
            # Which of the places on the curve it falls on.
            (number * MOST_READINGS // count).label("place"),
            ((number - 1) * MOST_READINGS // count).label("place_before"),
        )
        .join(ChargingSession, ChargingSession.id == MeterReading.session_id)
        .where(MeterReading.organisation_id == tenant.id, MeterReading.session_id == session_id)
        .subquery()
    )
    query = (
        select(all_of_them)
        .where((all_of_them.c.number == 1) | (all_of_them.c.place > all_of_them.c.place_before))
        .order_by(all_of_them.c.at)
    )
    async with tenant.as_member() as (db, _):
        known = await db.scalar(
            select(ChargingSession.id).where(
                ChargingSession.organisation_id == tenant.id, ChargingSession.id == session_id
            )
        )
        if known is None:
            raise not_found()
        return [
            ReadingOut.model_validate(row, from_attributes=True) for row in await db.execute(query)
        ]
