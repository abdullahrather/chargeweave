"""Keeping a charging point for a card.

The station itself turns the others away, so a reservation is a command like others. It ends when
its card charges, when it is cancelled, when the station drops it, or when its time is over.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel, Field, field_validator
from sqlalchemy import func, select

from chargeweave.commands import (
    CancelReservation,
    CommandOut,
    Evse,
    Reserve,
    give,
    status_of,
)
from chargeweave.inventory import find_station
from chargeweave.models import Card, Reservation, Station, StationCommand, Vehicle
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation

FURTHEST = timedelta(days=7)
# Stations with OCPP 1.6 take no longer card numbers.
LONGEST_16 = 20

type ReservationState = Literal["waiting", "active", "unsure"]
STATES: dict[str, ReservationState] = {
    "waiting": "waiting",
    "sent": "waiting",
    "accepted": "active",
    "unanswered": "unsure",
}


class ReservationIn(BaseModel):
    evse: Evse
    card_id: UUID
    until: AwareDatetime

    @field_validator("until")
    @classmethod
    def _soon(cls, until: datetime) -> datetime:
        if not timedelta() < until - datetime.now(UTC) <= FURTHEST:
            raise ValueError("not within the next days")
        return until


class ReservationOut(BaseModel):
    id: UUID
    state: ReservationState = Field(
        description="waiting: the station hasn't answered yet. active: it keeps the charging point."
        " unsure: it never answered, so it may or may not."
    )
    station_id: UUID
    station: str
    evse: int
    until: datetime
    card: str | None = Field(
        description="Its label. Null if it was deleted since. Technicians see no cards or vehicles."
    )
    vehicle_id: UUID | None
    vehicle: str | None


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Commands"])


@router.post(
    "/stations/{station_id}/reservations",
    status_code=202,
    operation_id="reserve",
    summary="Keep a charging point for a card, from now on (owners and operators)",
    description="What the station says to it is in the command. It keeps nothing that is in use.",
    responses=problems(401, 403, 404, 409, 422),
)
async def reserve(tenant: InOrganisation, station_id: UUID, body: ReservationIn) -> CommandOut:
    async with tenant.may("fleet.manage") as db:
        station = await find_station(db, tenant.id, station_id)
        card = await db.scalar(
            select(Card)
            .where(Card.organisation_id == tenant.id, Card.id == body.card_id)
            .with_for_update(read=True, key_share=True)
        )
        if card is None:
            raise not_found()
        if card.blocked or (card.expires_at and card.expires_at <= datetime.now(UTC)):
            raise Problem(409, "card_refused", "This card is blocked or has expired.")
        if station.ocpp_version == "1.6" and len(card.number) > LONGEST_16:
            raise Problem(409, "card_too_long", "The station takes no card numbers this long.")
        if station.ocpp_version == "1.6" and card.contract_serial:
            raise Problem(409, "no_contracts", "Contracts of cars need OCPP 2.0.1 at the station.")
        what = Reserve(kind="reserve", evse=body.evse, until=body.until)

        async def remember(command: StationCommand) -> None:
            db.add(
                Reservation(
                    id=command.id,
                    organisation_id=tenant.id,
                    station_id=station_id,
                    **body.model_dump(),
                )
            )

        return await give(tenant, db, station, what, remember)


@router.post(
    "/reservations/{reservation_id}/cancel",
    status_code=202,
    operation_id="cancelReservation",
    summary="Let everyone charge there again (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def cancel_reservation(tenant: InOrganisation, reservation_id: UUID) -> CommandOut:
    async with tenant.may("fleet.manage") as db:
        reservation = await db.scalar(
            select(Reservation).where(
                Reservation.organisation_id == tenant.id, Reservation.id == reservation_id
            )
        )
        if reservation is None:
            raise not_found()
        station = await find_station(db, tenant.id, reservation.station_id)
        what = CancelReservation(kind="cancel_reservation", reservation_id=reservation_id)
        return await give(tenant, db, station, what)


@router.get(
    "/reservations",
    operation_id="listReservations",
    summary="What is kept right now, by when it ends",
    responses=problems(401, 404, 422),
)
async def list_reservations(
    tenant: InOrganisation,
    site_id: Annotated[UUID | None, Query(description="Only those at this site.")] = None,
    station_id: Annotated[UUID | None, Query(description="Only those of this station.")] = None,
    vehicle_id: Annotated[UUID | None, Query(description="Only those for this vehicle.")] = None,
) -> list[ReservationOut]:
    query = (
        select(Reservation, StationCommand, Station.name, Card.label, Vehicle.id, Vehicle.name)
        .join(StationCommand, StationCommand.id == Reservation.id)
        .join(Station, Station.id == Reservation.station_id)
        .outerjoin(Card, Card.id == Reservation.card_id)
        .outerjoin(Vehicle, Vehicle.id == Card.vehicle_id)
        .where(
            Reservation.organisation_id == tenant.id,
            Reservation.ended_at.is_(None),
            Reservation.until > func.now(),
            StationCommand.status.in_(STATES),
        )
        .order_by(Reservation.until, Reservation.id)
    )
    if site_id:
        query = query.where(Station.site_id == site_id)
    if station_id:
        query = query.where(Reservation.station_id == station_id)
    if vehicle_id:
        query = query.where(Vehicle.id == vehicle_id)
    async with tenant.as_anyone() as db:
        hidden = "business.see" not in tenant.permissions
        return [
            ReservationOut(
                id=reservation.id,
                state=STATES[status_of(command)],
                station_id=reservation.station_id,
                station=station,
                evse=reservation.evse,
                until=reservation.until,
                card=None if hidden else card,
                vehicle_id=None if hidden else vehicle_id,
                vehicle=None if hidden else vehicle,
            )
            for reservation, command, station, card, vehicle_id, vehicle in await db.execute(query)
        ]
