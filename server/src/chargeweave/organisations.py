"""Organisations, their members and invitations, and the audit log."""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Self
from uuid import UUID, uuid7

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import ColumnElement, Select, and_, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.accounts import AccountMails, Email, Line, RequireSignIn, Token, may_email
from chargeweave.database import Database
from chargeweave.models import AuditEntry, Invitation, Membership, Organisation, OwnRole, User
from chargeweave.permissions import Permission, Permissions, Role, permissions_of
from chargeweave.problems import Problem, not_found, problems, too_many_tries
from chargeweave.rate_limits import Limit, network, require
from chargeweave.security import hash_token, new_token
from chargeweave.tenancy import (
    Action,
    InOrganisation,
    ask_as,
    enter,
    needs_sso,
    record,
    show_invitation,
)

INVITATION_LIFETIME = timedelta(days=7)

# Per person.
CREATE_LIMIT = Limit("create-organisation", tries=10, window=timedelta(days=1))
INVITE_LIMIT = Limit("invite", tries=50, window=timedelta(days=1))

Name = Annotated[Line, Field(min_length=1)]


class OrganisationName(BaseModel):
    name: Name


class OrganisationChange(BaseModel):
    """What is left out stays as it is."""

    name: Name | None = None
    accept_unknown_cards: bool | None = None
    forget_drivers_after: Annotated[int, Field(ge=1, le=120)] | None = Field(
        None, description="In months. `null` is never."
    )


class OwnRoleName(BaseModel):
    id: UUID
    name: str


class WithRole(BaseModel):
    role: Role
    own_role: OwnRoleName | None = Field(description="Which one, if it is `own`.")
    permissions: list[Permission] = Field(description="What it allows, besides seeing the network.")


class OrganisationOut(WithRole):
    id: UUID
    name: str
    accept_unknown_cards: bool = Field(
        description="Whether every card may charge, or only those that were added."
    )
    forget_drivers_after: int | None = Field(
        description="After so many months, sessions no longer say which card or vehicle it was."
        " `null` is never."
    )
    roaming: bool = Field(description="Whether it has said who it is to roaming partners.")
    needs_sso: bool = Field(
        False, description="Whether the person has to sign in with its single sign-on to get in."
    )


class MemberOut(WithRole):
    user_id: UUID
    name: str
    email: str


class RoleChoice(BaseModel):
    role: Role
    own_role_id: UUID | None = Field(None, description="Which one, if it is `own`.")

    @model_validator(mode="after")
    def _own_or_not(self) -> Self:
        if (self.role == "own") != (self.own_role_id is not None):
            raise ValueError("own_role_id belongs to the role own")
        return self


class Invite(RoleChoice):
    email: Email


class InvitationOut(WithRole):
    id: UUID
    email: str
    expires_at: datetime


class AcceptInvitation(BaseModel):
    token: Token


class AuditEntryOut(BaseModel):
    id: UUID
    at: datetime
    actor: str | None = Field(description="Their name; null once their account is deleted.")
    by_key: bool = Field(description="Whether it was an API key of this name.")
    action: Action
    details: dict[str, str]


router = APIRouter(tags=["Organisations"])


@router.get(
    "/organisations",
    operation_id="listOrganisations",
    summary="The organisations the person is in",
    responses=problems(401),
)
async def list_organisations(current: RequireSignIn, sessions: Database) -> list[OrganisationOut]:
    async with sessions.begin() as db:
        await ask_as(db, current.user.id)
        rows = await db.execute(
            select(
                Organisation.id,
                Organisation.name,
                Organisation.accept_unknown_cards,
                Organisation.forget_drivers_after,
                Organisation.roaming_party.is_not(None).label("roaming"),
                Organisation.sso_required,
                Membership.role,
                OwnRole,
            )
            .join(Membership, Membership.organisation_id == Organisation.id)
            .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
            .where(Membership.user_id == current.user.id)
            .order_by(Organisation.name, Organisation.id)
        )
        return [
            OrganisationOut(
                id=id_,
                name=name,
                accept_unknown_cards=accept,
                forget_drivers_after=forget,
                roaming=roaming,
                needs_sso=needs_sso(id_, current, role, required=required),
                **role_fields(role, own),
            )
            for id_, name, accept, forget, roaming, required, role, own in rows
        ]


@router.post(
    "/organisations",
    status_code=201,
    operation_id="createOrganisation",
    summary="Create an organisation and become its owner",
    responses=problems(401, 422, 429),
)
async def create_organisation(
    body: OrganisationName, current: RequireSignIn, sessions: Database
) -> OrganisationOut:
    await require(sessions, CREATE_LIMIT, str(current.user.id))
    new_id = uuid7()
    async with sessions.begin() as db:
        await enter(db, new_id)
        organisation = Organisation(id=new_id, name=body.name)
        db.add(organisation)
        await db.flush()
        db.add(Membership(organisation_id=new_id, user_id=current.user.id, role="owner"))
        record(db, new_id, current.user.id, "organisation.created", name=body.name)
        await db.refresh(organisation)
        return _out(organisation, "owner", None)


@router.get(
    "/organisations/{organisation_id}",
    operation_id="getOrganisation",
    summary="One organisation",
    responses=problems(401, 404, 422),
)
async def get_organisation(tenant: InOrganisation) -> OrganisationOut:
    async with tenant.as_anyone() as db:
        organisation = await db.get_one(Organisation, tenant.id)
        return _out(organisation, tenant.role, tenant.own_role, is_key=tenant.is_key)


@router.patch(
    "/organisations/{organisation_id}",
    operation_id="changeOrganisation",
    summary="Change an organisation's name and settings (owners)",
    responses=problems(401, 403, 404, 422),
)
async def change_organisation(tenant: InOrganisation, body: OrganisationChange) -> OrganisationOut:
    async with tenant.may("organisation.manage", alone=True) as db:
        organisation = await db.get_one(Organisation, tenant.id)
        if body.name is not None and body.name != organisation.name:
            tenant.record(db, "organisation.renamed", before=organisation.name, after=body.name)
            organisation.name = body.name
        accept = body.accept_unknown_cards
        if accept is not None and accept != organisation.accept_unknown_cards:
            tenant.record(db, "unknown_cards.accepted" if accept else "unknown_cards.refused")
            organisation.accept_unknown_cards = accept
        after = body.forget_drivers_after
        if "forget_drivers_after" in body.model_fields_set and (
            after != organisation.forget_drivers_after
        ):
            if after is None:
                tenant.record(db, "drivers.kept")
            else:
                tenant.record(db, "drivers.forgotten", months=str(after))
            organisation.forget_drivers_after = after
        return _out(organisation, tenant.role, tenant.own_role, is_key=tenant.is_key)


@router.get(
    "/organisations/{organisation_id}/members",
    operation_id="listMembers",
    summary="Who is in the organisation",
    responses=problems(401, 404, 422),
)
async def list_members(tenant: InOrganisation) -> list[MemberOut]:
    async with tenant.as_anyone() as db:
        rows = await db.execute(
            select(Membership.user_id, User.name, User.email, Membership.role, OwnRole)
            .join(User, User.id == Membership.user_id)
            .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
            .where(Membership.organisation_id == tenant.id, User.email.is_not(None))
            .order_by(User.name, User.id)
        )
        return [
            MemberOut(user_id=user_id, name=name, email=email, **role_fields(role, own))
            for user_id, name, email, role, own in rows
        ]


@router.patch(
    "/organisations/{organisation_id}/members/{user_id}",
    status_code=204,
    operation_id="setMemberRole",
    summary="Change a member's role (owners)",
    responses=problems(401, 403, 404, 409, 422),
)
async def set_member_role(tenant: InOrganisation, user_id: UUID, body: RoleChoice) -> None:
    async with tenant.may("members.manage", alone=True) as db:
        member, had, email = await _member(db, tenant.id, user_id)
        if (member.role, member.own_role_id) == (body.role, body.own_role_id):
            return
        gets = await chosen_role(db, tenant.id, body)
        tenant.must_have(allowed(member.role, had), role=member.role)
        tenant.must_have(allowed(body.role, gets), role=body.role)
        if member.role == "owner":
            await _require_another_owner(db, tenant.id)
        details = told("before", member.role, had) | told("after", body.role, gets)
        tenant.record(db, "member.role_changed", email=email, **details)
        member.role, member.own_role_id = body.role, body.own_role_id


@router.delete(
    "/organisations/{organisation_id}/members/{user_id}",
    status_code=204,
    operation_id="removeMember",
    summary="Remove a member (owners), or leave",
    responses=problems(401, 403, 404, 409, 422),
)
async def remove_member(tenant: InOrganisation, user_id: UUID) -> None:
    if user_id == tenant.user.id:
        async with tenant.as_anyone(alone=True) as db:
            await _remove(db, tenant, user_id)
    else:
        async with tenant.may("members.manage", alone=True) as db:
            await _remove(db, tenant, user_id)


async def _remove(db: AsyncSession, tenant: InOrganisation, user_id: UUID) -> None:
    member, had, email = await _member(db, tenant.id, user_id)
    if user_id != tenant.user.id:
        tenant.must_have(allowed(member.role, had), role=member.role)
    if member.role == "owner":
        await _require_another_owner(db, tenant.id)
    tenant.record(db, "member.left" if user_id == tenant.user.id else "member.removed", email=email)
    await db.delete(member)


@router.get(
    "/organisations/{organisation_id}/invitations",
    operation_id="listInvitations",
    summary="Invitations nobody has accepted yet (owners)",
    responses=problems(401, 403, 404, 422),
)
async def list_invitations(tenant: InOrganisation) -> list[InvitationOut]:
    async with tenant.may("members.manage") as db:
        rows = await db.execute(
            _invitations(tenant.id)
            .where(Invitation.expires_at > func.now())
            .order_by(Invitation.email)
        )
        return [
            InvitationOut(
                id=one.id, email=one.email, expires_at=one.expires_at, **role_fields(one.role, own)
            )
            for one, own in rows
        ]


@router.post(
    "/organisations/{organisation_id}/invitations",
    status_code=202,
    operation_id="invite",
    summary="Invite someone by email (owners); a new invitation replaces the last one",
    responses=problems(401, 403, 404, 409, 422, 429),
)
async def invite(
    tenant: InOrganisation,
    body: Invite,
    request: Request,
    sessions: Database,
    mails: AccountMails,
) -> None:
    await require(sessions, INVITE_LIMIT, str(tenant.user.id))
    if not await may_email(sessions, body.email, network(request)):
        raise too_many_tries()
    token, token_hash = new_token()
    async with tenant.may("members.manage", alone=True) as db:
        if await db.scalar(
            select(Membership.user_id)
            .join(User, User.id == Membership.user_id)
            .where(Membership.organisation_id == tenant.id, User.email == body.email)
        ):
            raise Problem(409, "already_member", "This address belongs to a member already.")
        gets = await chosen_role(db, tenant.id, body)
        tenant.must_have(allowed(body.role, gets), role=body.role)
        await _may_replace(db, tenant, Invitation.email == body.email)
        new = insert(Invitation).values(
            organisation_id=tenant.id,
            email=body.email,
            role=body.role,
            own_role_id=body.own_role_id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + INVITATION_LIFETIME,
        )
        await db.execute(
            new.on_conflict_do_update(
                index_elements=[Invitation.organisation_id, Invitation.email],
                set_={
                    "role": new.excluded.role,
                    "own_role_id": new.excluded.own_role_id,
                    "token_hash": new.excluded.token_hash,
                    "expires_at": new.excluded.expires_at,
                },
            )
        )
        tenant.record(db, "member.invited", email=body.email, **told("role", body.role, gets))
        name = await _name(db, tenant.id)
    mails.invited(body.email, tenant.user, name, token)


@router.delete(
    "/organisations/{organisation_id}/invitations/{invitation_id}",
    status_code=204,
    operation_id="revokeInvitation",
    summary="Take an invitation back (owners)",
    responses=problems(401, 403, 404, 422),
)
async def revoke_invitation(tenant: InOrganisation, invitation_id: UUID) -> None:
    async with tenant.may("members.manage", alone=True) as db:
        await _may_replace(db, tenant, Invitation.id == invitation_id)
        email = await db.scalar(
            delete(Invitation)
            .where(Invitation.organisation_id == tenant.id, Invitation.id == invitation_id)
            .returning(Invitation.email)
        )
        if email is None:
            raise not_found()
        tenant.record(db, "invitation.revoked", email=email)


@router.post(
    "/invitations/accept",
    operation_id="acceptInvitation",
    summary="Join an organisation with the link from the invitation",
    responses=problems(400, 401, 403, 422),
)
async def accept_invitation(
    body: AcceptInvitation, current: RequireSignIn, sessions: Database
) -> OrganisationOut:
    token_hash = hash_token(body.token)
    unusable = Problem(400, "invalid_token", "This link is unknown, used or expired.")
    async with sessions.begin() as db:
        await show_invitation(db, token_hash)
        found = await db.scalar(
            select(Invitation).where(
                Invitation.token_hash == token_hash, Invitation.expires_at > func.now()
            )
        )
        if found is None:
            raise unusable
        if found.email != current.user.email:
            raise Problem(403, "wrong_account", "This invitation is for another email address.")

        await enter(db, found.organisation_id)
        # Deleting it decides: it may have been used or taken back since it was read.
        given = (
            await db.execute(
                delete(Invitation)
                .where(Invitation.token_hash == token_hash)
                .returning(Invitation.role, Invitation.own_role_id)
            )
        ).one_or_none()
        if given is None:
            raise unusable
        # Someone who is a member by now keeps their role.
        joined = await db.scalar(
            insert(Membership)
            .values(
                organisation_id=found.organisation_id,
                user_id=current.user.id,
                role=given.role,
                own_role_id=given.own_role_id,
            )
            .on_conflict_do_nothing()
            .returning(Membership.role)
        )
        member, own, _ = await _member(db, found.organisation_id, current.user.id)
        if joined:
            record(
                db,
                found.organisation_id,
                current.user.id,
                "member.joined",
                email=current.user.email,
                **told("role", member.role, own),
            )
        return _out(await db.get_one(Organisation, found.organisation_id), member.role, own)


@router.get(
    "/organisations/{organisation_id}/audit-log",
    operation_id="listAuditLog",
    summary="Who did what, newest first (owners)",
    responses=problems(401, 403, 404, 422),
)
async def list_audit_log(
    tenant: InOrganisation,
    before: Annotated[
        UUID | None, Query(description="The last entry of the page before, for the next one.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AuditEntryOut]:
    entries = (
        select(
            AuditEntry.id,
            AuditEntry.created_at.label("at"),
            User.name.label("actor"),
            and_(User.id.is_not(None), User.email.is_(None)).label("by_key"),
            AuditEntry.action,
            AuditEntry.details,
        )
        .outerjoin(User, User.id == AuditEntry.actor_id)
        .where(AuditEntry.organisation_id == tenant.id)
        .order_by(AuditEntry.id.desc())
        .limit(limit)
    )
    if before:
        entries = entries.where(AuditEntry.id < before)
    async with tenant.may("audit.see") as db:
        rows = await db.execute(entries)
        return [AuditEntryOut.model_validate(row, from_attributes=True) for row in rows]


async def _name(db: AsyncSession, organisation_id: UUID) -> str:
    query = select(Organisation.name).where(Organisation.id == organisation_id)
    return (await db.execute(query)).scalar_one()


async def _member(
    db: AsyncSession, organisation_id: UUID, user_id: UUID
) -> tuple[Membership, OwnRole | None, str]:
    """The membership with its role, and the person's email address for the audit log."""
    row = (
        await db.execute(
            select(Membership, OwnRole, User.email)
            .join(User, User.id == Membership.user_id)
            .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
            .where(
                Membership.organisation_id == organisation_id,
                Membership.user_id == user_id,
                User.email.is_not(None),  # API keys are no members
            )
        )
    ).one_or_none()
    if row is None:
        raise not_found()
    return row[0], row[1], row[2]


async def chosen_role(
    db: AsyncSession, organisation_id: UUID, choice: RoleChoice
) -> OwnRole | None:
    """The organisation's own role that was chosen, if it is one."""
    if choice.own_role_id is None:
        return None
    own = await db.scalar(
        select(OwnRole).where(
            OwnRole.organisation_id == organisation_id, OwnRole.id == choice.own_role_id
        )
    )
    if own is None:
        raise not_found()
    return own


def _invitations(organisation_id: UUID) -> Select[Invitation, OwnRole]:
    return (
        select(Invitation, OwnRole)
        .outerjoin(OwnRole, OwnRole.id == Invitation.own_role_id)
        .where(Invitation.organisation_id == organisation_id)
    )


async def _may_replace(
    db: AsyncSession, tenant: InOrganisation, which: ColumnElement[bool]
) -> None:
    """An invitation to more than the person may do isn't theirs to take back."""
    for one, own in await db.execute(_invitations(tenant.id).where(which)):
        tenant.must_have(allowed(one.role, own), role=one.role)


def allowed(role: str, own: OwnRole | None, *, is_key: bool = False) -> Permissions:
    return permissions_of(role, own.permissions if own else None, is_key=is_key)


def role_fields(role: str, own: OwnRole | None, *, is_key: bool = False) -> Any:
    """The fields of WithRole."""
    return {
        "role": role,
        "own_role": own and OwnRoleName(id=own.id, name=own.name),
        "permissions": sorted(allowed(role, own, is_key=is_key)),
    }


def told(field: str, role: str, own: OwnRole | None) -> dict[str, str]:
    """For the audit log. The organisation's own role is there by its name, like this one:

    {"role": "own", "own_role": "Night shift"}
    """
    return {field: role} | ({f"own_{field}": own.name} if own else {})


async def another_owner(db: AsyncSession, organisation_id: UUID) -> bool:
    """Whether there is more than one."""
    owners = await db.scalar(
        select(func.count())
        .select_from(Membership)
        .where(Membership.organisation_id == organisation_id, Membership.role == "owner")
    )
    return owners != 1


async def _require_another_owner(db: AsyncSession, organisation_id: UUID) -> None:
    if not await another_owner(db, organisation_id):
        raise Problem(409, "last_owner", "The organisation needs at least one owner.")


def _out(
    organisation: Organisation, role: str, own: OwnRole | None, *, is_key: bool = False
) -> OrganisationOut:
    return OrganisationOut(
        id=organisation.id,
        name=organisation.name,
        accept_unknown_cards=organisation.accept_unknown_cards,
        forget_drivers_after=organisation.forget_drivers_after,
        roaming=organisation.roaming_party is not None,
        **role_fields(role, own, is_key=is_key),
    )
