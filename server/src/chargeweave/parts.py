"""Spare parts: which there are, how many are where, and which a ticket used.

How many there are is never written down, only what moved: the sum of the movements of a part at a
place. Movements can't be changed. A mistake is put right by another one, such as by counting.
"""

from collections import defaultdict
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import func, select, union_all
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from chargeweave.models import Part, PartMovement, PartPlace, Ticket, User, sorted_as_read
from chargeweave.organisations import Name
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation

MOST = 100_000
type Count = Annotated[int, Field(ge=1, le=MOST)]
type Kind = Literal["arrived", "moved", "removed", "counted", "used", "returned"]


class PartIn(BaseModel):
    name: Name
    number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = Field(
        None, description="The manufacturer's number for it."
    )
    few: Annotated[int, Field(ge=0, le=MOST)] | None = Field(
        None, description="With this many or fewer left in all, it is running out. Null: never."
    )


class PartStock(BaseModel):
    place_id: UUID
    count: int = Field(
        description="Below zero if tickets used more than there should have been. Then count again."
    )


class PartOut(PartIn):
    id: UUID
    count: int = Field(description="In all places together.")
    running_out: bool
    stock: list[PartStock] = Field(description="Only places where there are some, or below zero.")


class PlaceIn(BaseModel):
    name: Name = Field(description="Such as a store or a van.")


class PlaceOut(PlaceIn):
    id: UUID


class NewMovement(BaseModel):
    kind: Literal["arrived", "moved", "removed", "counted"]
    part_id: UUID
    place_id: UUID
    to_place_id: UUID | None = Field(None, description="Only of a move.")
    count: Annotated[int, Field(ge=0, le=MOST)] = Field(
        description="How many. If counted: how many there are now."
    )
    note: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
        | None
    ) = None

    @model_validator(mode="after")
    def _makes_sense(self) -> Self:
        if (self.kind == "moved") != (self.to_place_id is not None):
            raise ValueError("a move, and nothing else, has another place")
        if self.to_place_id == self.place_id:
            raise ValueError("the other place is the same one")
        if self.kind != "counted" and self.count == 0:
            raise ValueError("at least one")
        return self


class MovementOut(BaseModel):
    id: UUID
    at: datetime
    by: str | None = Field(description="Null if the person has no account any more.")
    kind: Kind
    part_id: UUID
    part: str
    place: str
    to_place: str | None
    change: int = Field(description="At the place. A move adds the same number to the other one.")
    ticket_id: UUID | None
    ticket_number: int | None
    note: str | None


class PartUse(BaseModel):
    part_id: UUID
    place_id: UUID = Field(description="Where it was taken from.")
    count: Count = 1


class TicketPartOut(BaseModel):
    id: UUID
    part_id: UUID
    part: str
    number: str | None
    place: str
    count: int
    at: datetime
    by: str | None = Field(description="Null if the person has no account any more.")


router = APIRouter(prefix="/organisations/{organisation_id}", tags=["Parts"])


@router.get(
    "/parts",
    operation_id="listParts",
    summary="All spare parts, and how many are where",
    responses=problems(401, 404, 422),
)
async def list_parts(tenant: InOrganisation) -> list[PartOut]:
    async with tenant.as_anyone() as db:
        found = await db.scalars(
            select(Part)
            .where(Part.organisation_id == tenant.id, Part.gone_at.is_(None))
            .order_by(sorted_as_read(Part.name), Part.id)
        )
        stock = await _stock(db, tenant.id)
        return [_describe(part, stock[part.id]) for part in found]


@router.post(
    "/parts",
    status_code=201,
    operation_id="addPart",
    summary="Add a spare part (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_part(tenant: InOrganisation, body: PartIn) -> PartOut:
    async with tenant.may("upkeep.manage") as db:
        part = Part(organisation_id=tenant.id, **_wanted(body))
        db.add(part)
        tenant.record(db, "part.added", name=body.name)
        await _flush(db, "part_known", "Another part has this name.")
        return _describe(part, {})


@router.put(
    "/parts/{part_id}",
    operation_id="changePart",
    summary="Change a spare part (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_part(tenant: InOrganisation, part_id: UUID, body: PartIn) -> PartOut:
    async with tenant.may("upkeep.manage") as db:
        part = await _part(db, tenant.id, part_id)
        wanted = _wanted(body)
        if any(getattr(part, name) != value for name, value in wanted.items()):
            for name, value in wanted.items():
                setattr(part, name, value)
            tenant.record(db, "part.changed", name=body.name)
            await _flush(db, "part_known", "Another part has this name.")
        return _describe(part, (await _stock(db, tenant.id, part.id))[part.id])


@router.delete(
    "/parts/{part_id}",
    status_code=204,
    operation_id="deletePart",
    summary="Delete a spare part of which there are none left (owners and operators)",
    description="What was done with it stays.",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_part(tenant: InOrganisation, part_id: UUID) -> None:
    async with tenant.may("upkeep.manage") as db:
        part = await _part(db, tenant.id, part_id)
        if any((await _stock(db, tenant.id, part.id))[part.id].values()):
            raise Problem(409, "parts_left", "There are still some. Remove them first.")
        part.gone_at = func.now()
        tenant.record(db, "part.deleted", name=part.name)


@router.get(
    "/part-places",
    operation_id="listPartPlaces",
    summary="All places where spare parts are",
    responses=problems(401, 404, 422),
)
async def list_part_places(tenant: InOrganisation) -> list[PlaceOut]:
    async with tenant.as_anyone() as db:
        found = await db.scalars(
            select(PartPlace)
            .where(PartPlace.organisation_id == tenant.id, PartPlace.gone_at.is_(None))
            .order_by(sorted_as_read(PartPlace.name), PartPlace.id)
        )
        return [PlaceOut(id=place.id, name=place.name) for place in found]


@router.post(
    "/part-places",
    status_code=201,
    operation_id="addPartPlace",
    summary="Add a place for spare parts (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_part_place(tenant: InOrganisation, body: PlaceIn) -> PlaceOut:
    async with tenant.may("upkeep.manage") as db:
        place = PartPlace(organisation_id=tenant.id, name=body.name)
        db.add(place)
        tenant.record(db, "part_place.added", name=body.name)
        await _flush(db, "place_known", "Another place has this name.")
        return PlaceOut(id=place.id, name=place.name)


@router.put(
    "/part-places/{place_id}",
    operation_id="changePartPlace",
    summary="Rename a place for spare parts (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_part_place(tenant: InOrganisation, place_id: UUID, body: PlaceIn) -> PlaceOut:
    async with tenant.may("upkeep.manage") as db:
        place = await _place(db, tenant.id, place_id)
        if place.name != body.name:
            place.name = body.name
            tenant.record(db, "part_place.changed", name=body.name)
            await _flush(db, "place_known", "Another place has this name.")
        return PlaceOut(id=place.id, name=place.name)


@router.delete(
    "/part-places/{place_id}",
    status_code=204,
    operation_id="deletePartPlace",
    summary="Delete a place where no spare parts are left (owners and operators)",
    description="What was done there stays.",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_part_place(tenant: InOrganisation, place_id: UUID) -> None:
    async with tenant.may("upkeep.manage") as db:
        # Nothing can come here while this looks whether it is empty.
        place = await _place(db, tenant.id, place_id, alone=True)
        if any(counts.get(place.id) for counts in (await _stock(db, tenant.id)).values()):
            raise Problem(409, "parts_left", "There are still parts here. Move them first.")
        place.gone_at = func.now()
        tenant.record(db, "part_place.deleted", name=place.name)


@router.get(
    "/part-movements",
    operation_id="listPartMovements",
    summary="What was done with spare parts, the newest first",
    responses=problems(401, 404, 422),
)
async def list_part_movements(
    tenant: InOrganisation,
    part_id: UUID | None = None,
    skip: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[MovementOut]:
    to_place = aliased(PartPlace)
    query = (
        select(PartMovement, Part.name, PartPlace.name, to_place.name, Ticket.number, User.name)
        .join(Part, Part.id == PartMovement.part_id)
        .join(PartPlace, PartPlace.id == PartMovement.place_id)
        .outerjoin(to_place, to_place.id == PartMovement.to_place_id)
        .outerjoin(Ticket, Ticket.id == PartMovement.ticket_id)
        .outerjoin(User, User.id == PartMovement.by_id)
        .where(PartMovement.organisation_id == tenant.id)
        .order_by(PartMovement.at.desc(), PartMovement.id.desc())
        .offset(skip)
        .limit(limit)
    )
    if part_id:
        query = query.where(PartMovement.part_id == part_id)
    async with tenant.as_anyone() as db:
        return [
            MovementOut.model_validate(
                {
                    "id": moved.id,
                    "at": moved.at,
                    "by": by,
                    "kind": moved.kind,
                    "part_id": moved.part_id,
                    "part": part,
                    "place": place,
                    "to_place": other,
                    "change": moved.change,
                    "ticket_id": moved.ticket_id,
                    "ticket_number": number,
                    "note": moved.note,
                }
            )
            for moved, part, place, other, number, by in await db.execute(query)
        ]


@router.put(
    "/part-movements/{movement_id}",
    operation_id="movePart",
    summary="Add, move, remove or count spare parts (everyone but viewers)",
    description="Whoever sends it makes its id, a new UUID. The same id once more changes nothing, "
    "so it can be sent again if no answer came. Gives the part as it is now.",
    responses=problems(401, 403, 404, 409, 422),
)
async def move_part(tenant: InOrganisation, movement_id: UUID, body: NewMovement) -> PartOut:
    async with tenant.may("tickets.work") as db:
        # Movements of a part happen one after the other.
        part = await _part(db, tenant.id, body.part_id)
        there = (await _stock(db, tenant.id, part.id))[part.id]
        if not await _is_known(db, tenant.id, movement_id):
            place = await _place(db, tenant.id, body.place_id)
            if body.to_place_id:
                await _place(db, tenant.id, body.to_place_id)
            change = body.count
            if body.kind == "counted":
                change -= there.get(place.id, 0)
            elif body.kind in ("moved", "removed"):
                if there.get(place.id, 0) < body.count:
                    raise Problem(409, "too_few", "There aren't that many here.")
                change = -change
            db.add(
                PartMovement(
                    organisation_id=tenant.id,
                    id=movement_id,
                    by_id=tenant.user.id,
                    kind=body.kind,
                    part_id=part.id,
                    place_id=place.id,
                    change=change,
                    to_place_id=body.to_place_id,
                    note=body.note,
                )
            )
            await db.flush()
            there = (await _stock(db, tenant.id, part.id))[part.id]
        return _describe(part, there)


async def use(db: AsyncSession, ticket: Ticket, use_id: UUID, body: PartUse, by: UUID) -> bool:
    """Whether anything changed. The technician has put the part in already, so it counts even if
    there shouldn't have been any, or if the part or place was deleted before the phone had a
    signal again."""
    part = await _part(db, ticket.organisation_id, body.part_id, or_gone=True)
    if await _is_known(db, ticket.organisation_id, use_id):
        return False
    place = await _place(db, ticket.organisation_id, body.place_id, or_gone=True)
    db.add(
        PartMovement(
            organisation_id=ticket.organisation_id,
            id=use_id,
            by_id=by,
            kind="used",
            part_id=part.id,
            place_id=place.id,
            change=-body.count,
            ticket_id=ticket.id,
        )
    )
    await db.flush()
    return True


async def give_back(db: AsyncSession, ticket: Ticket, use_id: UUID, by: UUID) -> bool:
    """Whether anything changed. The part goes back to where it came from."""
    used = await db.scalar(
        select(PartMovement).where(
            PartMovement.organisation_id == ticket.organisation_id,
            PartMovement.id == use_id,
            PartMovement.ticket_id == ticket.id,
            PartMovement.kind == "used",
        )
    )
    if used is None:
        raise not_found()
    back = select(PartMovement.id).where(
        PartMovement.organisation_id == ticket.organisation_id, PartMovement.undoes == use_id
    )
    if await db.scalar(back):
        return False
    db.add(
        PartMovement(
            organisation_id=ticket.organisation_id,
            id=func.uuidv7(),
            by_id=by,
            kind="returned",
            part_id=used.part_id,
            place_id=used.place_id,
            change=-used.change,
            ticket_id=ticket.id,
            undoes=use_id,
        )
    )
    await db.flush()
    return True


async def parts_of(db: AsyncSession, organisation_id: UUID, ticket_id: UUID) -> list[TicketPartOut]:
    """What a ticket used and didn't give back, the first one first."""
    back = aliased(PartMovement)
    rows = await db.execute(
        select(PartMovement, Part.name, Part.number, PartPlace.name, User.name)
        .join(Part, Part.id == PartMovement.part_id)
        .join(PartPlace, PartPlace.id == PartMovement.place_id)
        .outerjoin(User, User.id == PartMovement.by_id)
        .outerjoin(
            back,
            (back.organisation_id == PartMovement.organisation_id)
            & (back.undoes == PartMovement.id),
        )
        .where(
            PartMovement.organisation_id == organisation_id,
            PartMovement.ticket_id == ticket_id,
            PartMovement.kind == "used",
            back.id.is_(None),
        )
        .order_by(PartMovement.at, PartMovement.id)
    )
    return [
        TicketPartOut(
            id=used.id,
            part_id=used.part_id,
            part=part,
            number=number,
            place=place,
            count=-used.change,
            at=used.at,
            by=by,
        )
        for used, part, number, place, by in rows
    ]


async def _stock(
    db: AsyncSession, organisation_id: UUID, part_id: UUID | None = None
) -> defaultdict[UUID, dict[UUID, int]]:
    """How many of each part are at each place that hasn't been deleted."""
    here = select(
        PartMovement.part_id.label("part"),
        PartMovement.place_id.label("place"),
        PartMovement.change.label("change"),
    ).where(PartMovement.organisation_id == organisation_id)
    moved = select(PartMovement.part_id, PartMovement.to_place_id, -PartMovement.change).where(
        PartMovement.organisation_id == organisation_id, PartMovement.to_place_id.is_not(None)
    )
    if part_id:
        here = here.where(PartMovement.part_id == part_id)
        moved = moved.where(PartMovement.part_id == part_id)
    both = union_all(here, moved).subquery()
    total = func.sum(both.c.change)
    query = (
        select(both.c.part, both.c.place, total)
        .join(PartPlace, PartPlace.id == both.c.place)
        .where(PartPlace.gone_at.is_(None))
        .group_by(both.c.part, both.c.place)
        .having(total != 0)
        .order_by(both.c.place)
    )
    stock: defaultdict[UUID, dict[UUID, int]] = defaultdict(dict)
    for part, place, count in await db.execute(query):
        stock[part][place] = count
    return stock


def _describe(part: Part, stock: dict[UUID, int]) -> PartOut:
    count = sum(stock.values())
    return PartOut(
        id=part.id,
        name=part.name,
        number=part.number,
        few=part.few,
        count=count,
        running_out=part.few is not None and count <= part.few,
        stock=[PartStock(place_id=place, count=number) for place, number in stock.items()],
    )


def _wanted(body: PartIn) -> dict[str, str | int | None]:
    return {"name": body.name, "number": body.number or None, "few": body.few}


async def _is_known(db: AsyncSession, organisation_id: UUID, movement_id: UUID) -> bool:
    known = select(PartMovement.id).where(
        PartMovement.organisation_id == organisation_id, PartMovement.id == movement_id
    )
    return await db.scalar(known) is not None


async def _part(
    db: AsyncSession, organisation_id: UUID, part_id: UUID, or_gone: bool = False
) -> Part:
    """The part, whose movements nobody else can add to until this is over."""
    part = await db.scalar(
        select(Part)
        .where(Part.organisation_id == organisation_id, Part.id == part_id)
        .with_for_update()
    )
    if part is None or (part.gone_at and not or_gone):
        raise not_found()
    return part


async def _place(
    db: AsyncSession,
    organisation_id: UUID,
    place_id: UUID,
    alone: bool = False,
    or_gone: bool = False,
) -> PartPlace:
    """The place, which can't be deleted until this is over."""
    place = await db.scalar(
        select(PartPlace)
        .where(PartPlace.organisation_id == organisation_id, PartPlace.id == place_id)
        .with_for_update(read=not alone)
    )
    if place is None or (place.gone_at and not or_gone):
        raise not_found()
    return place


async def _flush(db: AsyncSession, code: str, detail: str) -> None:
    try:
        await db.flush()
    except IntegrityError as error:
        raise Problem(409, code, detail) from error
