"""Checklists: what has to be checked at a station, step by step.

A ticket gets a copy of a checklist. So what was asked and answered there stays as it was, also when
the checklist is changed or deleted later.
"""

from datetime import datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import (
    Checklist,
    Ticket,
    TicketChecklist,
    TicketPhoto,
    TicketStep,
    User,
    sorted_as_read,
)
from chargeweave.organisations import Name
from chargeweave.photos import step_of
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation

type AnswerKind = Literal["check", "number", "text", "photo"]
type Answer = (
    bool
    | Annotated[float, Field(allow_inf_nan=False)]
    | Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
)


class Step(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] = (
        Field(description="What to check, measure or write down.")
    )
    answer: AnswerKind = Field(
        "check",
        description="check: fine or not. number: a reading. text: some words. photo: one or more.",
    )
    unit: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)] | None
    ) = Field(None, description="Of a number.")
    required: bool = Field(True, description="A ticket can't be done without its answer.")

    @model_validator(mode="after")
    def _only_numbers_have_units(self) -> Self:
        if self.unit and self.answer != "number":
            raise ValueError("only numbers have a unit")
        return self


class ChecklistIn(BaseModel):
    name: Name
    steps: Annotated[list[Step], Field(min_length=1, max_length=100)]


class ChecklistOut(ChecklistIn):
    id: UUID


class TicketStepOut(BaseModel):
    id: UUID
    text: str
    answer: AnswerKind
    unit: str | None
    required: bool
    value: bool | float | str | None = Field(
        description="True or false for a check, false meaning that something is wrong. "
        "True for a photo once there is one. Null: not answered yet."
    )
    answered_at: datetime | None
    answered_by: str | None = Field(description="Null also if the person has no account any more.")


class TicketChecklistOut(BaseModel):
    id: UUID
    name: str
    steps: list[TicketStepOut]


router = APIRouter(prefix="/organisations/{organisation_id}/checklists", tags=["Tickets"])


@router.get(
    "",
    operation_id="listChecklists",
    summary="All checklists that tickets can get",
    responses=problems(401, 404, 422),
)
async def list_checklists(tenant: InOrganisation) -> list[ChecklistOut]:
    async with tenant.as_anyone() as db:
        found = await db.scalars(
            select(Checklist)
            .where(Checklist.organisation_id == tenant.id)
            .order_by(sorted_as_read(Checklist.name), Checklist.id)
        )
        return [_describe(checklist) for checklist in found]


@router.post(
    "",
    status_code=201,
    operation_id="addChecklist",
    summary="Add a checklist (owners and operators)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_checklist(tenant: InOrganisation, body: ChecklistIn) -> ChecklistOut:
    async with tenant.may("upkeep.manage") as db:
        checklist = Checklist(organisation_id=tenant.id, **body.model_dump())
        db.add(checklist)
        tenant.record(db, "checklist.added", name=body.name)
        await _flush(db)
        return _describe(checklist)


@router.put(
    "/{checklist_id}",
    operation_id="changeChecklist",
    summary="Change a checklist (owners and operators)",
    description="Tickets that have it already keep it as it was.",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_checklist(
    tenant: InOrganisation, checklist_id: UUID, body: ChecklistIn
) -> ChecklistOut:
    async with tenant.may("upkeep.manage") as db:
        checklist = await _find(db, tenant.id, checklist_id)
        wanted = body.model_dump()
        if wanted != {"name": checklist.name, "steps": checklist.steps}:
            checklist.name, checklist.steps = wanted["name"], wanted["steps"]
            tenant.record(db, "checklist.changed", name=body.name)
            await _flush(db)
        return _describe(checklist)


@router.delete(
    "/{checklist_id}",
    status_code=204,
    operation_id="deleteChecklist",
    summary="Delete a checklist (owners and operators)",
    description="Tickets that have it already keep it.",
    responses=problems(401, 403, 404, 422),
)
async def delete_checklist(tenant: InOrganisation, checklist_id: UUID) -> None:
    async with tenant.may("upkeep.manage") as db:
        checklist = await _find(db, tenant.id, checklist_id)
        tenant.record(db, "checklist.deleted", name=checklist.name)
        await db.delete(checklist)


async def copy_to(db: AsyncSession, ticket: Ticket, checklist_id: UUID) -> str:
    """Gives a ticket a copy of a checklist, and returns the checklist's name."""
    checklist = await _find(db, ticket.organisation_id, checklist_id)
    known = select(TicketChecklist.id).where(
        TicketChecklist.organisation_id == ticket.organisation_id,
        TicketChecklist.ticket_id == ticket.id,
        TicketChecklist.name == checklist.name,
    )
    if await db.scalar(known):
        raise Problem(409, "checklist_used", "The ticket has this checklist already.")
    copy = TicketChecklist(
        organisation_id=ticket.organisation_id, ticket_id=ticket.id, name=checklist.name
    )
    db.add(copy)
    await db.flush()
    db.add_all(
        TicketStep(
            organisation_id=ticket.organisation_id, checklist_id=copy.id, position=position, **step
        )
        for position, step in enumerate(checklist.steps)
    )
    await db.flush()
    return checklist.name


async def take_from(db: AsyncSession, ticket: Ticket, copy_id: UUID) -> str:
    """Takes a checklist that nobody has begun from a ticket, and returns its name."""
    copy = await db.scalar(
        select(TicketChecklist).where(
            TicketChecklist.organisation_id == ticket.organisation_id,
            TicketChecklist.ticket_id == ticket.id,
            TicketChecklist.id == copy_id,
        )
    )
    if copy is None:
        raise not_found()
    photo = select(TicketPhoto.id).where(
        TicketPhoto.organisation_id == TicketStep.organisation_id,
        TicketPhoto.step_id == TicketStep.id,
    )
    answered = select(TicketStep.id).where(
        TicketStep.organisation_id == ticket.organisation_id,
        TicketStep.checklist_id == copy.id,
        TicketStep.answered_at.is_not(None) | photo.exists(),
    )
    if await db.scalar(answered.limit(1)):
        raise Problem(409, "checklist_begun", "Some of its steps have answers or photos already.")
    await db.delete(copy)
    return copy.name


async def write_answer(
    db: AsyncSession, ticket: Ticket, step_id: UUID, value: Answer | None, by: UUID
) -> bool:
    """Whether anything changed. The same answer once more, sent by an app that didn't hear
    back, doesn't count."""
    step = await step_of(db, ticket, step_id)
    if step.answer == "photo":
        raise Problem(422, "wrong_answer", "The answer to this step is its photos.")
    if (
        value is not None
        and type(value) is not {"check": bool, "number": float, "text": str}[step.answer]
    ):
        raise Problem(422, "wrong_answer", f"The answer to this step has to be a {step.answer}.")
    if step.value == value:
        return False
    step.value = value
    step.answered_at = None if value is None else func.now()
    step.answered_by = None if value is None else by
    await db.flush()
    return True


async def missing(db: AsyncSession, ticket: Ticket) -> bool:
    """Whether a required step has no answer yet."""
    found = await db.scalar(
        select(TicketStep.id)
        .join(TicketChecklist, TicketChecklist.id == TicketStep.checklist_id)
        .where(
            TicketStep.organisation_id == ticket.organisation_id,
            TicketChecklist.ticket_id == ticket.id,
            TicketStep.required,
            TicketStep.answered_at.is_(None),
        )
        .limit(1)
    )
    return found is not None


async def checklists_of(
    db: AsyncSession, organisation_id: UUID, ticket_id: UUID
) -> list[TicketChecklistOut]:
    rows = await db.execute(
        select(TicketChecklist, TicketStep, User.name)
        .join(TicketStep, TicketStep.checklist_id == TicketChecklist.id)
        .outerjoin(User, User.id == TicketStep.answered_by)
        .where(
            TicketChecklist.organisation_id == organisation_id,
            TicketChecklist.ticket_id == ticket_id,
        )
        .order_by(TicketChecklist.id, TicketStep.position)
        .execution_options(populate_existing=True)
    )
    found: dict[UUID, TicketChecklistOut] = {}
    for checklist, step, name in rows:
        copy = TicketChecklistOut(id=checklist.id, name=checklist.name, steps=[])
        own: dict[str, Any] = {
            field: getattr(step, field)
            for field in TicketStepOut.model_fields
            if field != "answered_by"
        }
        found.setdefault(checklist.id, copy).steps.append(TicketStepOut(**own, answered_by=name))
    return list(found.values())


def _describe(checklist: Checklist) -> ChecklistOut:
    return ChecklistOut.model_validate(
        {"id": checklist.id, "name": checklist.name, "steps": checklist.steps}
    )


async def _find(db: AsyncSession, organisation_id: UUID, checklist_id: UUID) -> Checklist:
    checklist = await db.scalar(
        select(Checklist).where(
            Checklist.organisation_id == organisation_id, Checklist.id == checklist_id
        )
    )
    if checklist is None:
        raise not_found()
    return checklist


async def _flush(db: AsyncSession) -> None:
    try:
        await db.flush()
    except IntegrityError as error:
        raise Problem(409, "checklist_known", "Another checklist has this name.") from error
