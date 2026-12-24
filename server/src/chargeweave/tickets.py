"""Tickets: work at a station or a site, who does it, and what has happened to it so far.

Each change and each note is an entry of its own, which the server can add but not change. So the
story of a ticket is complete, also when several people work on it.
"""

from datetime import date, datetime
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import array
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave import emails
from chargeweave.alarms import Kind as AlarmKind
from chargeweave.alarms import announce_at, detail_for, find_alarm, take
from chargeweave.checklists import (
    Answer,
    TicketChecklistOut,
    checklists_of,
    copy_to,
    missing,
    take_from,
    write_answer,
)
from chargeweave.inventory import find_site, find_station
from chargeweave.models import (
    Alarm,
    Membership,
    Organisation,
    Site,
    Station,
    Ticket,
    TicketEntry,
    User,
)
from chargeweave.organisations import Name
from chargeweave.parts import PartUse, TicketPartOut, give_back, parts_of, use
from chargeweave.permissions import roles_with
from chargeweave.photos import (
    TicketPhotoOut,
    is_there,
    keep,
    load,
    photos_of,
    receive,
    step_of,
    throw_away,
)
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation, Tenant

type Kind = Literal["repair", "maintenance", "installation"]
type Priority = Literal["urgent", "high", "normal", "low"]
type State = Literal["open", "in_progress", "waiting", "done"]
PRIORITIES: list[Priority] = ["urgent", "high", "normal", "low"]

type Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class NewTicket(BaseModel):
    title: Name
    description: Text | None = None
    kind: Kind = "repair"
    priority: Priority = "normal"
    due_on: date | None = None
    assigned_to: UUID | None = Field(None, description="A member who isn't a viewer.")
    site_id: UUID | None = Field(None, description="If it is about a site as a whole.")
    station_id: UUID | None = None
    alarm_id: UUID | None = Field(
        None, description="Then it is about the station or site of the alarm, and takes it."
    )
    checklist_id: UUID | None = Field(None, description="The ticket gets a copy of it.")

    @model_validator(mode="after")
    def _one_place(self) -> Self:
        if [self.site_id, self.station_id, self.alarm_id].count(None) != 2:
            raise ValueError("either a site, a station or an alarm")
        return self


class TicketChange(BaseModel):
    """What isn't there stays as it is."""

    title: Name | None = Field(None, description="Null: it stays.")
    description: Text | None = None
    kind: Kind | None = Field(None, description="Null: it stays.")
    priority: Priority | None = Field(None, description="Null: it stays.")
    state: State | None = Field(None, description="Null: it stays.")
    due_on: date | None = None
    assigned_to: UUID | None = Field(None, description="A member who isn't a viewer.")
    note: Text | None = Field(None, description="Said about it, as part of the same entry.")
    id: UUID | None = Field(
        None,
        description="A new UUID, made by whoever sends the change. The same one once more changes "
        "nothing, so it can be sent again if no answer came.",
    )


class ChecklistChoice(BaseModel):
    checklist_id: UUID


class StepAnswer(BaseModel):
    value: Answer | None = Field(
        description="True or false for a check, a number, or text. Null takes the answer back."
    )


class TicketOut(BaseModel):
    id: UUID
    number: int = Field(description="What people call it. Each organisation counts from 1.")
    title: str
    description: str | None
    kind: Kind
    priority: Priority
    state: State
    site_id: UUID
    site: str
    station_id: UUID | None = Field(description="Null if it is about the whole site.")
    station: str | None
    due_on: date | None
    assigned_to: UUID | None
    assignee: str | None = Field(description="The name of the person who does it.")
    created_at: datetime
    changed_at: datetime
    done_at: datetime | None


class TicketAlarm(BaseModel):
    id: UUID
    kind: AlarmKind
    detail: str | None
    since: datetime
    closed_at: datetime | None = Field(description="Null as long as it goes on.")


class TicketEntryOut(BaseModel):
    id: UUID
    at: datetime
    by: str | None = Field(description="Null if the person has no account any more.")
    note: str | None
    changes: dict[str, tuple[str | None, str | None]] = Field(
        description="What was changed, each with the value before and after. People by name."
    )


class TicketStory(TicketOut):
    alarm: TicketAlarm | None = Field(description="The one it was made for.")
    checklists: list[TicketChecklistOut]
    photos: list[TicketPhotoOut] = Field(description="The oldest first.")
    parts: list[TicketPartOut] = Field(description="What it used, the first one first.")
    entries: list[TicketEntryOut] = Field(
        description="What happened to it, the oldest first. The first is its beginning."
    )


router = APIRouter(prefix="/organisations/{organisation_id}/tickets", tags=["Tickets"])


@router.get(
    "",
    operation_id="listTickets",
    summary="Tickets that are not done, the most urgent first, or those that are, newest first",
    responses=problems(401, 404, 422),
)
async def list_tickets(
    tenant: InOrganisation,
    done: bool = False,
    mine: Annotated[bool, Query(description="Only those of the person asking.")] = False,
    site_id: UUID | None = None,
    station_id: UUID | None = None,
    skip: Annotated[int, Query(ge=0, le=100_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[TicketOut]:
    query = _named(tenant.id).where((Ticket.state == "done") == done).offset(skip).limit(limit)
    if done:
        query = query.order_by(Ticket.done_at.desc(), Ticket.id.desc())
    else:
        query = query.order_by(
            func.array_position(array(PRIORITIES), Ticket.priority),
            Ticket.due_on.asc().nulls_last(),
            Ticket.id,
        )
    if mine:
        query = query.where(Ticket.assigned_to == tenant.user.id)
    if site_id:
        query = query.where(Ticket.site_id == site_id)
    if station_id:
        query = query.where(Ticket.station_id == station_id)
    async with tenant.as_anyone() as db:
        return [TicketOut(**_fields(*row)) for row in await db.execute(query)]


@router.post(
    "",
    status_code=201,
    operation_id="addTicket",
    summary="Make a ticket (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_ticket(tenant: InOrganisation, body: NewTicket, request: Request) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        site, station, alarm = body.site_id, body.station_id, None
        if body.alarm_id:
            alarm = await find_alarm(db, tenant.id, body.alarm_id)
            known = select(Ticket.id).where(
                Ticket.organisation_id == tenant.id, Ticket.alarm_id == alarm.id
            )
            if await db.scalar(known):
                raise Problem(409, "ticket_known", "This alarm already has a ticket.")
            site, station = alarm.site_id, alarm.station_id
            await take(db, tenant, alarm)
        elif station:
            site = (await find_station(db, tenant.id, station)).site_id
        elif site:
            await find_site(db, tenant.id, site)
        worker = await _worker(db, tenant.id, body.assigned_to) if body.assigned_to else None
        # One after the other, so that no two get the same number.
        key = func.hashtextextended(f"tickets {tenant.id}", 0)
        await db.execute(select(func.pg_advisory_xact_lock(key)))
        last = await db.scalar(
            select(func.max(Ticket.number)).where(Ticket.organisation_id == tenant.id)
        )
        ticket = Ticket(
            organisation_id=tenant.id,
            number=(last or 0) + 1,
            **body.model_dump(exclude={"site_id", "station_id", "checklist_id"}),
            site_id=site,
            station_id=station,
        )
        db.add(ticket)
        await db.flush()
        _write(db, tenant, ticket)
        if body.checklist_id:
            await copy_to(db, ticket, body.checklist_id)
        await announce_at(db, tenant.id, ticket.site_id, ticket.station_id)
        organisation = await db.get_one(Organisation, tenant.id)
        story = await _story(db, tenant, ticket.id)
    _tell(request, tenant, organisation, story, worker)
    return story


@router.get(
    "/{ticket_id}",
    operation_id="getTicket",
    summary="A ticket and what has happened to it",
    responses=problems(401, 404, 422),
)
async def get_ticket(tenant: InOrganisation, ticket_id: UUID) -> TicketStory:
    async with tenant.as_anyone() as db:
        return await _story(db, tenant, ticket_id)


@router.patch(
    "/{ticket_id}",
    operation_id="changeTicket",
    summary="Change a ticket or say something about it (everyone but viewers)",
    description="It can't be done while a required step of its checklists has no answer.",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_ticket(
    tenant: InOrganisation, ticket_id: UUID, body: TicketChange, request: Request
) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _locked(db, tenant.id, ticket_id)
        if body.id:
            known = select(TicketEntry.id).where(
                TicketEntry.organisation_id == tenant.id,
                TicketEntry.ticket_id == ticket.id,
                TicketEntry.sent_as == body.id,
            )
            if await db.scalar(known):
                return await _story(db, tenant, ticket.id)
        wanted = body.model_dump(exclude_unset=True, exclude={"note", "id"})
        for name in ("title", "kind", "priority", "state"):
            if wanted.get(name, "") is None:
                del wanted[name]
        changed = {name: new for name, new in wanted.items() if getattr(ticket, name) != new}
        if not changed and not body.note:
            if body.id:
                # Remembered all the same, or it could undo a later change when it's sent again.
                _write(db, tenant, ticket, sent_as=body.id)
                await db.flush()
            return await _story(db, tenant, ticket.id)
        if changed.get("state") == "done" and await missing(db, ticket):
            raise Problem(409, "steps_missing", "Some required steps have no answer yet.")
        said = {
            name: [_said(getattr(ticket, name)), _said(new)]
            for name, new in changed.items()
            if name != "assigned_to"
        }
        worker = None
        if "assigned_to" in changed:
            before, after = ticket.assigned_to, changed["assigned_to"]
            worker = await _worker(db, tenant.id, after) if after else None
            said["assigned_to"] = [
                await db.scalar(select(User.name).where(User.id == before)) if before else None,
                worker.name if worker else None,
            ]
        for name, new in changed.items():
            setattr(ticket, name, new)
        if "state" in changed:
            ticket.done_at = func.now() if ticket.state == "done" else None
        ticket.changed_at = func.now()
        _write(db, tenant, ticket, body.note, said, body.id)
        await db.flush()
        await announce_at(db, tenant.id, ticket.site_id, ticket.station_id)
        organisation = await db.get_one(Organisation, tenant.id)
        story = await _story(db, tenant, ticket.id)
    _tell(request, tenant, organisation, story, worker)
    return story


@router.post(
    "/{ticket_id}/checklists",
    status_code=201,
    operation_id="useChecklist",
    summary="Give a ticket a copy of a checklist (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def use_checklist(
    tenant: InOrganisation, ticket_id: UUID, body: ChecklistChoice
) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        name = await copy_to(db, ticket, body.checklist_id)
        _write(db, tenant, ticket, changes={"checklist": [None, name]})
        return await _touched(db, tenant, ticket)


@router.delete(
    "/{ticket_id}/checklists/{copy_id}",
    operation_id="dropChecklist",
    summary="Take a checklist without answers from a ticket (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def drop_checklist(tenant: InOrganisation, ticket_id: UUID, copy_id: UUID) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        name = await take_from(db, ticket, copy_id)
        _write(db, tenant, ticket, changes={"checklist": [name, None]})
        return await _touched(db, tenant, ticket)


@router.put(
    "/{ticket_id}/steps/{step_id}",
    operation_id="answerStep",
    summary="Answer a step of a ticket's checklists (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def answer_step(
    tenant: InOrganisation, ticket_id: UUID, step_id: UUID, body: StepAnswer
) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        if await write_answer(db, ticket, step_id, body.value, tenant.user.id):
            return await _touched(db, tenant, ticket)
        return await _story(db, tenant, ticket.id)


_JPEG: dict[str, Any] = {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}
_PHOTO: dict[str, Any] = _JPEG | dict.fromkeys(("image/png", "image/webp"), _JPEG["image/jpeg"])


@router.put(
    "/{ticket_id}/photos/{photo_id}",
    operation_id="addPhoto",
    summary="Add a photo to a ticket (everyone but viewers)",
    description="Whoever sends it makes its id, a new UUID. The same id once more changes nothing, "
    "so it can be sent again if no answer came. At most 8 MB and 40 for a ticket. It is made "
    "smaller, and only the picture is kept, not where or with what it was taken.",
    openapi_extra={"requestBody": {"required": True, "content": _PHOTO}},
    responses=problems(401, 403, 404, 409, 413, 422),
)
async def add_photo(
    tenant: InOrganisation,
    ticket_id: UUID,
    photo_id: UUID,
    request: Request,
    step_id: Annotated[
        UUID | None, Query(description="The step of a checklist that it belongs to.")
    ] = None,
) -> TicketStory:
    # Whether it may be sent at all, before anything is read.
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        if step_id:
            await step_of(db, ticket, step_id)
        if await is_there(db, ticket, photo_id):
            return await _story(db, tenant, ticket.id)
    drawn = await receive(request)
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        if not await is_there(db, ticket, photo_id):
            await keep(db, ticket, photo_id, step_id, drawn, tenant.user.id)
            return await _touched(db, tenant, ticket)
        return await _story(db, tenant, ticket.id)


@router.get(
    "/{ticket_id}/photos/{photo_id}",
    operation_id="getPhoto",
    summary="A photo of a ticket",
    response_class=Response,
    responses={200: {"content": _JPEG}} | problems(401, 404, 422),
)
async def get_photo(
    tenant: InOrganisation,
    ticket_id: UUID,
    photo_id: UUID,
    small: Annotated[bool, Query(description="480 pixels at most, for lists.")] = False,
) -> Response:
    async with tenant.as_anyone() as db:
        image = await load(db, tenant.id, ticket_id, photo_id, small)
    # It never changes, but others may use the same computer.
    return Response(image, 200, {"Cache-Control": "private, max-age=3600"}, "image/jpeg")


@router.delete(
    "/{ticket_id}/photos/{photo_id}",
    operation_id="deletePhoto",
    summary="Take a photo from a ticket (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_photo(tenant: InOrganisation, ticket_id: UUID, photo_id: UUID) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        await throw_away(db, ticket, photo_id)
        return await _touched(db, tenant, ticket)


@router.put(
    "/{ticket_id}/parts/{use_id}",
    operation_id="usePart",
    summary="Note that a ticket used a spare part (everyone but viewers)",
    description="Whoever sends it makes its id, a new UUID. The same id once more changes nothing, "
    "so it can be sent again if no answer came. It counts even if there shouldn't be that many.",
    responses=problems(401, 403, 404, 409, 422),
)
async def use_part(
    tenant: InOrganisation, ticket_id: UUID, use_id: UUID, body: PartUse
) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        if await use(db, ticket, use_id, body, tenant.user.id):
            return await _touched(db, tenant, ticket)
        return await _story(db, tenant, ticket.id)


@router.delete(
    "/{ticket_id}/parts/{use_id}",
    operation_id="giveBackPart",
    summary="Put a spare part back that a ticket didn't use after all (everyone but viewers)",
    responses=problems(401, 403, 404, 409, 422),
)
async def give_back_part(tenant: InOrganisation, ticket_id: UUID, use_id: UUID) -> TicketStory:
    async with tenant.may("tickets.work") as db:
        ticket = await _still_open(db, tenant.id, ticket_id)
        if await give_back(db, ticket, use_id, tenant.user.id):
            return await _touched(db, tenant, ticket)
        return await _story(db, tenant, ticket.id)


async def _locked(db: AsyncSession, organisation_id: UUID, ticket_id: UUID) -> Ticket:
    """The ticket, which nobody else can change until this is over."""
    ticket = await db.scalar(
        select(Ticket)
        .where(Ticket.organisation_id == organisation_id, Ticket.id == ticket_id)
        .with_for_update()
    )
    if ticket is None:
        raise not_found()
    return ticket


async def _still_open(db: AsyncSession, organisation_id: UUID, ticket_id: UUID) -> Ticket:
    """What was checked stays as it was once the work is done."""
    ticket = await _locked(db, organisation_id, ticket_id)
    if ticket.state == "done":
        raise Problem(409, "ticket_done", "The ticket is done. Open it again to change this.")
    return ticket


async def _touched(db: AsyncSession, tenant: Tenant, ticket: Ticket) -> TicketStory:
    """Says that something about the ticket has changed, and what it is like now."""
    ticket.changed_at = func.now()
    await db.flush()
    await announce_at(db, ticket.organisation_id, ticket.site_id, ticket.station_id)
    return await _story(db, tenant, ticket.id)


def _tell(
    request: Request,
    tenant: Tenant,
    organisation: Organisation,
    ticket: TicketStory,
    worker: User | None,
) -> None:
    """Emails the person who has just got the ticket, unless they took it themselves."""
    if worker is None or worker.id == tenant.user.id or ticket.state == "done":
        return
    state = request.app.state
    page = f"{worker.locale}/organisations/{tenant.id}/tickets/{ticket.id}"
    mail = emails.ticket(
        worker,
        tenant.user.name,
        organisation.name,
        ticket.number,
        ticket.title,
        f"{state.web_url.rstrip('/')}/{page}",
    )
    state.background.run("an email about a ticket", state.mailer.send(mail))


def _said(value: date | str | None) -> str | None:
    return value.isoformat() if isinstance(value, date) else value


def _write(
    db: AsyncSession,
    tenant: Tenant,
    ticket: Ticket,
    note: str | None = None,
    changes: dict[str, list[str | None]] | None = None,
    sent_as: UUID | None = None,
) -> None:
    db.add(
        TicketEntry(
            organisation_id=tenant.id,
            ticket_id=ticket.id,
            by_id=tenant.user.id,
            note=note,
            changes=changes or {},
            sent_as=sent_as,
        )
    )


async def _worker(db: AsyncSession, organisation_id: UUID, user_id: UUID) -> User:
    """A member who can be given work."""
    worker = await db.scalar(
        select(User)
        .join(Membership, Membership.user_id == User.id)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.user_id == user_id,
            Membership.role.in_(roles_with("tickets.work")),
        )
        # Whoever is removed at this moment waits.
        .with_for_update(of=Membership, read=True, key_share=True)
    )
    if worker is None:
        raise not_found()
    return worker


def _named(organisation_id: UUID) -> Select[Ticket, str, str, str]:
    """Tickets with the names of their site, station and the person who does them."""
    return (
        select(Ticket, Site.name, Station.name, User.name)
        .join(Site, Site.id == Ticket.site_id)
        .outerjoin(Station, Station.id == Ticket.station_id)
        .outerjoin(User, User.id == Ticket.assigned_to)
        .where(Ticket.organisation_id == organisation_id)
    )


def _fields(ticket: Ticket, site: str, station: str | None, assignee: str | None) -> dict[str, Any]:
    names = {"site": site, "station": station, "assignee": assignee}
    own = TicketOut.model_fields.keys() - names.keys()
    return {name: getattr(ticket, name) for name in own} | names


async def _story(db: AsyncSession, tenant: Tenant, ticket_id: UUID) -> TicketStory:
    organisation_id = tenant.id
    row = (
        await db.execute(
            _named(organisation_id)
            .where(Ticket.id == ticket_id)
            .execution_options(populate_existing=True)
        )
    ).one_or_none()
    if row is None:
        raise not_found()
    alarm_id = row[0].alarm_id
    alarm = await db.get(Alarm, alarm_id) if alarm_id else None
    entries = await db.execute(
        select(TicketEntry, User.name)
        .outerjoin(User, User.id == TicketEntry.by_id)
        .where(TicketEntry.organisation_id == organisation_id, TicketEntry.ticket_id == ticket_id)
        .order_by(TicketEntry.id)
    )
    return TicketStory(
        **_fields(*row),
        alarm=TicketAlarm.model_validate(alarm, from_attributes=True).model_copy(
            update={"detail": detail_for(tenant.permissions, alarm)}
        )
        if alarm
        else None,
        checklists=await checklists_of(db, organisation_id, ticket_id),
        photos=await photos_of(db, organisation_id, ticket_id),
        parts=await parts_of(db, organisation_id, ticket_id),
        entries=[
            TicketEntryOut.model_validate(
                {
                    "id": entry.id,
                    "at": entry.at,
                    "by": name,
                    "note": entry.note,
                    "changes": entry.changes,
                }
            )
            for entry, name in entries
            if entry.note or entry.changes or not entry.sent_as
        ],
    )
