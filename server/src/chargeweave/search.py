"""Finds stations, sites, tickets, vehicles and cards by what people remember of them."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import (
    Integer,
    Select,
    SQLColumnExpression,
    String,
    any_,
    cast,
    func,
    literal,
    select,
)

from chargeweave.accounts import Line
from chargeweave.models import Card, Site, Station, Ticket, Vehicle, sorted_as_read
from chargeweave.problems import problems
from chargeweave.tenancy import InOrganisation

# Of each kind.
MOST = 6


class Hit(BaseModel):
    kind: Literal["station", "site", "ticket", "vehicle", "card"]
    id: UUID
    name: str
    about: str = Field(
        description="The station's site and identity, an address, a ticket's number and place, a"
        " plate, or a card number."
    )


router = APIRouter(prefix="/organisations/{organisation_id}/search", tags=["Search"])


@router.get(
    "",
    operation_id="search",
    summary="Stations, sites, tickets, vehicles and cards that have all the words",
    description="Looks at names, identities, serial numbers, addresses, plates and card"
    " numbers. Viewers don't get cards, technicians neither those nor vehicles.",
    responses=problems(401, 404, 422),
)
async def search(
    tenant: InOrganisation, q: Annotated[Line, Query(min_length=1, max_length=100)]
) -> list[Hit]:
    words = q.split()
    station_about = Site.name + " · " + Station.identity
    ticket_about = (
        "#"
        + cast(Ticket.number, String)
        + " · "
        + func.coalesce(Station.name + ", ", "")
        + Site.name
    )
    kinds = [
        _find(
            "station",
            select(Station.id, Station.name, station_about.label("about"))
            .join(Site, Site.id == Station.site_id)
            .where(Station.organisation_id == tenant.id),
            Station.name,
            station_about + " " + func.coalesce(Station.serial_number, ""),
            words,
        ),
        _find(
            "site",
            select(Site.id, Site.name, Site.address.label("about")).where(
                Site.organisation_id == tenant.id
            ),
            Site.name,
            Site.address,
            words,
        ),
        _find(
            "ticket",
            select(Ticket.id, Ticket.title.label("name"), ticket_about.label("about"))
            .join(Site, Site.id == Ticket.site_id)
            .outerjoin(Station, Station.id == Ticket.station_id)
            .where(Ticket.organisation_id == tenant.id),
            Ticket.title,
            ticket_about,
            words,
        ),
    ]
    vehicles = _find(
        "vehicle",
        select(Vehicle.id, Vehicle.name, func.coalesce(Vehicle.plate, "").label("about")).where(
            Vehicle.organisation_id == tenant.id
        ),
        Vehicle.name,
        func.coalesce(Vehicle.plate, ""),
        words,
    )
    cards = _find(
        "card",
        select(Card.id, Card.label.label("name"), Card.number.label("about")).where(
            Card.organisation_id == tenant.id
        ),
        Card.label,
        Card.number,
        words,
    )
    async with tenant.as_anyone() as db:
        if "business.see" in tenant.permissions:
            kinds.append(vehicles)
        if "fleet.manage" in tenant.permissions:
            kinds.append(cards)
        return [
            Hit.model_validate(row, from_attributes=True)
            for query in kinds
            for row in await db.execute(query)
        ]


def _find(
    kind: str,
    query: Select[UUID, str, str],
    name: SQLColumnExpression[str],
    more: SQLColumnExpression[str],
    words: list[str],
) -> Select[UUID, str, str, str]:
    everything = name + " " + more
    whole = func.string_to_array(func.lower(everything), " ")
    return (
        query.add_columns(literal(kind, String).label("kind"))
        .where(*(everything.icontains(word, autoescape=True) for word in words))
        # What starts like that is most likely meant, then what has the words as whole ones: "bay 3"
        # is not the bay with a 3 in its serial number.
        .order_by(
            name.istartswith(" ".join(words), autoescape=True).desc(),
            sum(
                (cast(func.lower(word) == any_(whole), Integer) for word in words), literal(0)
            ).desc(),
            sorted_as_read(name),
        )
        .limit(MOST)
    )
