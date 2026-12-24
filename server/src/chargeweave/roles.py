"""Roles that an organisation makes itself: a name, and what those who have it may do.

Nobody can give out more than they may do themselves, neither by a role nor by what is in it.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import Invitation, Membership, OwnRole, User
from chargeweave.organisations import Name, WithRole, role_fields
from chargeweave.permissions import ROLES, Permission, with_needed
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation


class OwnRoleIn(BaseModel):
    name: Name
    permissions: Annotated[
        list[Permission], AfterValidator(lambda chosen: sorted(with_needed(chosen)))
    ] = Field(description="Those that others need, such as `business.see`, are added.")


class RoleOut(WithRole):
    members: int = Field(description="So many have it. API keys don't count.")


router = APIRouter(prefix="/organisations/{organisation_id}/roles", tags=["Organisations"])


@router.get(
    "",
    operation_id="listRoles",
    summary="The usual roles, then the organisation's own by name (who gives them)",
    responses=problems(401, 403, 404, 422),
)
async def list_roles(tenant: InOrganisation) -> list[RoleOut]:
    async with tenant.may("members.manage", "integrations.manage") as db:
        counted = await db.execute(
            select(Membership.role, Membership.own_role_id, func.count())
            .join(User, User.id == Membership.user_id)
            .where(Membership.organisation_id == tenant.id, User.email.is_not(None))
            .group_by(Membership.role, Membership.own_role_id)
        )
        having = {(role, own_id): count for role, own_id, count in counted}
        own_ones = await db.scalars(
            select(OwnRole)
            .where(OwnRole.organisation_id == tenant.id)
            .order_by(func.lower(OwnRole.name))
        )
        return [
            RoleOut(members=having.get((role, None), 0), **role_fields(role, None))
            for role in ROLES
        ] + [
            RoleOut(members=having.get(("own", own.id), 0), **role_fields("own", own))
            for own in own_ones
        ]


@router.post(
    "",
    status_code=201,
    operation_id="addRole",
    summary="Make a role (who manages members)",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_role(tenant: InOrganisation, body: OwnRoleIn) -> RoleOut:
    async with tenant.may("members.manage", alone=True) as db:
        tenant.must_have(body.permissions)
        role = OwnRole(organisation_id=tenant.id, name=body.name, permissions=body.permissions)
        db.add(role)
        await _flush(db)
        tenant.record(db, "role.added", name=body.name, permissions=", ".join(body.permissions))
        return RoleOut(members=0, **role_fields("own", role))


@router.put(
    "/{role_id}",
    status_code=204,
    operation_id="changeRole",
    summary="Change a role, for everybody who has it (who manages members)",
    responses=problems(401, 403, 404, 409, 422),
)
async def change_role(tenant: InOrganisation, role_id: UUID, body: OwnRoleIn) -> None:
    async with tenant.may("members.manage", alone=True) as db:
        role = await _find(db, tenant.id, role_id)
        tenant.must_have([*role.permissions, *body.permissions])
        if role.name != body.name:
            tenant.record(db, "role.renamed", before=role.name, after=body.name)
            role.name = body.name
        if role.permissions != body.permissions:
            tenant.record(
                db,
                "role.changed",
                name=body.name,
                before=", ".join(role.permissions),
                after=", ".join(body.permissions),
            )
            role.permissions = body.permissions
        await _flush(db)


@router.delete(
    "/{role_id}",
    status_code=204,
    operation_id="deleteRole",
    summary="Delete a role that nobody has (who manages members)",
    responses=problems(401, 403, 404, 409, 422),
)
async def delete_role(tenant: InOrganisation, role_id: UUID) -> None:
    async with tenant.may("members.manage", alone=True) as db:
        role = await _find(db, tenant.id, role_id)
        tenant.must_have(role.permissions)
        # Nobody can accept these any more.
        await db.execute(
            delete(Invitation).where(
                Invitation.organisation_id == tenant.id,
                Invitation.own_role_id == role_id,
                Invitation.expires_at <= func.now(),
            )
        )
        await db.delete(role)
        try:
            await db.flush()
        except IntegrityError as error:
            raise Problem(
                409, "role_in_use", "A member, an invitation, an API key or single sign-on has it."
            ) from error
        tenant.record(db, "role.deleted", name=role.name)


async def _find(db: AsyncSession, organisation_id: UUID, role_id: UUID) -> OwnRole:
    role = await db.scalar(
        select(OwnRole).where(OwnRole.organisation_id == organisation_id, OwnRole.id == role_id)
    )
    if role is None:
        raise not_found()
    return role


async def _flush(db: AsyncSession) -> None:
    try:
        await db.flush()
    except IntegrityError as error:
        raise Problem(409, "role_known", "There is a role with this name already.") from error
