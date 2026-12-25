"""What we know about a person: a copy for them, and deleting it.

docs/personal-data.md says what is kept for how long, and why.
"""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.accounts import AccountMails, Me, RequireSignIn
from chargeweave.database import Database
from chargeweave.models import (
    AuditEntry,
    Conversation,
    Membership,
    Organisation,
    OwnRole,
    PartMovement,
    Passkey,
    Question,
    Session,
    Ticket,
    TicketChecklist,
    TicketEntry,
    TicketPhoto,
    TicketStep,
    User,
)
from chargeweave.organisations import another_owner
from chargeweave.passkeys import RequireConfirmed
from chargeweave.permissions import Role
from chargeweave.problems import Problem, problems
from chargeweave.rate_limits import Limit, require
from chargeweave.tenancy import alone_in, ask_as, enter, record

COPY_LIMIT = Limit("copy-of-account", tries=20, window=timedelta(days=1))


class Account(Me):
    created_at: datetime
    email_verified_at: datetime | None


class SignInCopy(BaseModel):
    device_name: str
    created_at: datetime
    expires_at: datetime


class PasskeyCopy(BaseModel):
    name: str
    created_at: datetime
    last_used_at: datetime | None


class Did(BaseModel):
    at: datetime
    action: str


class Wrote(BaseModel):
    """A note on a ticket."""

    at: datetime
    ticket: int
    note: str


class Answered(BaseModel):
    """A step of a ticket's checklist."""

    at: datetime
    ticket: int
    step: str
    answer: bool | float | str


class Photographed(BaseModel):
    at: datetime
    ticket: int


class Moved(BaseModel):
    """Spare parts."""

    at: datetime
    kind: str
    change: int
    note: str | None


class Asked(BaseModel):
    """The assistant."""

    at: datetime
    question: str
    answer: str


class InOrganisationCopy(BaseModel):
    id: UUID
    name: str
    role: Role
    own_role: str | None
    member_since: datetime
    alarm_emails: bool
    did: list[Did] = Field(description="From the organisation's log.")
    notes: list[Wrote]
    answers: list[Answered]
    photos: list[Photographed]
    parts: list[Moved]
    questions: list[Asked]


class PersonalData(BaseModel):
    """Everything that is stored about a person and their work."""

    account: Account
    sign_ins: list[SignInCopy]
    passkeys: list[PasskeyCopy]
    organisations: list[InOrganisationCopy]


router = APIRouter(tags=["Accounts"])


@router.get(
    "/me/copy",
    operation_id="copyMyData",
    summary="Everything that is stored about you",
    description="Of organisations that you have left, nothing is in it.",
    responses=problems(401, 429),
)
async def copy_my_data(current: RequireSignIn, sessions: Database) -> PersonalData:
    user_id = current.user.id
    await require(sessions, COPY_LIMIT, str(user_id))
    async with sessions.begin() as db:
        user = await db.get_one(User, user_id)
        sign_ins = await _rows(
            db,
            select(Session.device_name, Session.created_at, Session.expires_at)
            .where(Session.user_id == user_id)
            .order_by(Session.created_at),
        )
        passkeys = await _rows(
            db,
            select(Passkey.name, Passkey.created_at, Passkey.last_used_at)
            .where(Passkey.user_id == user_id)
            .order_by(Passkey.id),
        )
        await ask_as(db, user_id)
        members = await _rows(
            db,
            select(
                Organisation.id,
                Organisation.name,
                Membership.role,
                OwnRole.name.label("own_role"),
                Membership.created_at.label("member_since"),
                Membership.alarm_emails,
            )
            .join(Membership, Membership.organisation_id == Organisation.id)
            .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
            .where(Membership.user_id == user_id)
            .order_by(Organisation.name, Organisation.id),
        )
        return PersonalData(
            account=Account.model_validate(user, from_attributes=True),
            sign_ins=[SignInCopy(**row._mapping) for row in sign_ins],
            passkeys=[PasskeyCopy(**row._mapping) for row in passkeys],
            organisations=[
                InOrganisationCopy(**row._mapping, **await _work(db, row.id, user_id))
                for row in members
            ],
        )


async def _work(db: AsyncSession, organisation_id: UUID, user_id: UUID) -> dict[str, Any]:
    """What the person did there, as InOrganisationCopy has it."""
    await enter(db, organisation_id)
    queries = {
        "did": select(AuditEntry.created_at.label("at"), AuditEntry.action)
        .where(AuditEntry.actor_id == user_id)
        .order_by(AuditEntry.id),
        "notes": select(TicketEntry.at, Ticket.number.label("ticket"), TicketEntry.note)
        .join(Ticket, Ticket.id == TicketEntry.ticket_id)
        .where(TicketEntry.by_id == user_id, TicketEntry.note.is_not(None))
        .order_by(TicketEntry.id),
        "answers": select(
            TicketStep.answered_at.label("at"),
            Ticket.number.label("ticket"),
            TicketStep.text.label("step"),
            TicketStep.value.label("answer"),
        )
        .join(TicketChecklist, TicketChecklist.id == TicketStep.checklist_id)
        .join(Ticket, Ticket.id == TicketChecklist.ticket_id)
        .where(TicketStep.answered_by == user_id, TicketStep.value.is_not(None))
        .order_by(TicketStep.answered_at),
        "photos": select(TicketPhoto.at, Ticket.number.label("ticket"))
        .join(Ticket, Ticket.id == TicketPhoto.ticket_id)
        .where(TicketPhoto.by_id == user_id)
        .order_by(TicketPhoto.at),
        "parts": select(PartMovement.at, PartMovement.kind, PartMovement.change, PartMovement.note)
        .where(PartMovement.by_id == user_id)
        .order_by(PartMovement.at),
        "questions": select(Question.asked_at.label("at"), Question.question, Question.answer)
        .join(Conversation, Conversation.id == Question.conversation_id)
        .where(Conversation.user_id == user_id)
        .order_by(Question.id),
    }
    return {name: [{**row._mapping} for row in await _rows(db, q)] for name, q in queries.items()}


async def _rows(db: AsyncSession, query: Any) -> list[Row[Any]]:
    return [*await db.execute(query)]


@router.delete(
    "/me",
    status_code=204,
    operation_id="deleteMe",
    summary="Delete your account",
    description="Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`."
    " While you are the only owner of an organisation it is 409 `last_owner`. What you did for an"
    " organisation stays there, without your name.",
    responses=problems(401, 403, 409),
)
async def delete_me(current: RequireConfirmed, sessions: Database, mails: AccountMails) -> None:
    user_id = current.user.id
    async with sessions.begin() as db:
        await ask_as(db, user_id)
        # Always in the same order, so that two at once don't wait for each other.
        members = select(Membership.organisation_id).where(Membership.user_id == user_id)
        for organisation_id in [*await db.scalars(members.order_by(Membership.organisation_id))]:
            await alone_in(db, organisation_id)
            await enter(db, organisation_id)
            role = await db.scalar(
                select(Membership.role).where(
                    Membership.organisation_id == organisation_id, Membership.user_id == user_id
                )
            )
            if role == "owner" and not await another_owner(db, organisation_id):
                raise Problem(409, "last_owner", "An organisation would be left without an owner.")
            if role:
                record(db, organisation_id, user_id, "member.deleted_account")
        await db.flush()
        await db.execute(select(func.delete_account(user_id)))
    mails.account_deleted(current.user)
