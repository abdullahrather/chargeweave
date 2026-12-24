"""Keys for programs that use the API for an organisation.

A key has a role, like a member, so everything asks for its permissions the same way and names it
as the one who did something. It can't manage members or keys, and it always ends one day.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import aliased

from chargeweave.database import Database
from chargeweave.models import ApiKey, Membership, OwnRole, User
from chargeweave.organisations import Name, RoleChoice, WithRole, allowed, chosen_role, role_fields
from chargeweave.problems import not_found, problems
from chargeweave.rate_limits import Limit, require
from chargeweave.security import KEY_PREFIX, new_token
from chargeweave.tenancy import InOrganisation

ADD_LIMIT = Limit("add-api-key", tries=50, window=timedelta(days=1))


class ApiKeyIn(RoleChoice):
    name: Name
    days: Annotated[int, Field(ge=1, le=366)] = Field(description="So long it is valid.")

    @model_validator(mode="after")
    def _no_owner(self) -> Self:
        if self.role == "owner":
            raise ValueError("a key can't be an owner")
        return self


class ApiKeyOut(WithRole):
    id: UUID
    name: str
    begins: str = Field(description="How the key begins, to tell it from others.")
    created_at: datetime
    created_by: str | None = Field(description="Null once their account is deleted.")
    expires_at: datetime
    expired: bool
    last_used_at: datetime | None = Field(description="To the minute.")


class NewApiKey(ApiKeyOut):
    key: str = Field(description="Only shown now. The server keeps no more than a hash.")


router = APIRouter(prefix="/organisations/{organisation_id}/api-keys", tags=["Organisations"])


@router.get(
    "",
    operation_id="listApiKeys",
    summary="Keys for programs (who manages integrations)",
    responses=problems(401, 403, 404, 422),
)
async def list_api_keys(tenant: InOrganisation) -> list[ApiKeyOut]:
    creator = aliased(User)
    async with tenant.may("integrations.manage") as db:
        rows = await db.execute(
            select(
                ApiKey,
                User.name,
                creator.name,
                Membership.role,
                OwnRole,
                ApiKey.expires_at <= func.now(),
            )
            .join(User, User.id == ApiKey.user_id)
            .join(Membership, Membership.user_id == ApiKey.user_id)
            .outerjoin(creator, creator.id == ApiKey.created_by)
            .outerjoin(OwnRole, OwnRole.id == Membership.own_role_id)
            .where(ApiKey.organisation_id == tenant.id, Membership.organisation_id == tenant.id)
            .order_by(ApiKey.user_id.desc())
        )
        return [
            ApiKeyOut(
                id=key.user_id,
                name=name,
                begins=key.begins,
                created_at=key.created_at,
                created_by=by,
                expires_at=key.expires_at,
                expired=expired,
                last_used_at=key.last_used_at,
                **role_fields(role, own, is_key=True),
            )
            for key, name, by, role, own, expired in rows
        ]


@router.post(
    "",
    status_code=201,
    operation_id="addApiKey",
    summary="Make a key for a program (who manages integrations)",
    description="Send it like the token from signing in. Whatever its role allows, it can't manage"
    " members, roles or keys.",
    responses=problems(401, 403, 404, 422, 429),
)
async def add_api_key(tenant: InOrganisation, body: ApiKeyIn, sessions: Database) -> NewApiKey:
    await require(sessions, ADD_LIMIT, str(tenant.user.id))
    token, token_hash = new_token(KEY_PREFIX)
    async with tenant.may("integrations.manage", alone=True) as db:
        own = await chosen_role(db, tenant.id, body)
        tenant.must_have(allowed(body.role, own))
        user = User(name=body.name, locale=tenant.user.locale)
        db.add(user)
        await db.flush()
        db.add(
            Membership(
                organisation_id=tenant.id,
                user_id=user.id,
                role=body.role,
                own_role_id=body.own_role_id,
                alarm_emails=False,
            )
        )
        await db.flush()
        key = ApiKey(
            user_id=user.id,
            organisation_id=tenant.id,
            token_hash=token_hash,
            begins=token[: len(KEY_PREFIX) + 4],
            created_by=tenant.user.id,
            created_at=datetime.now(UTC),
            expires_at=datetime.now(UTC) + timedelta(days=body.days),
        )
        db.add(key)
        await db.flush()
        tenant.record(db, "key.added", name=body.name, begins=key.begins)
        return NewApiKey(
            id=user.id,
            name=body.name,
            begins=key.begins,
            created_at=key.created_at,
            created_by=tenant.user.name,
            expires_at=key.expires_at,
            expired=False,
            last_used_at=None,
            key=token,
            **role_fields(body.role, own, is_key=True),
        )


@router.delete(
    "/{key_id}",
    status_code=204,
    operation_id="deleteApiKey",
    summary="Delete a key; it stops working at once (who manages integrations)",
    description="Also one that may do more than the person, because a key that got out has to go.",
    responses=problems(401, 403, 404, 422),
)
async def delete_api_key(tenant: InOrganisation, key_id: UUID) -> None:
    async with tenant.may("integrations.manage") as db:
        found = (
            await db.execute(
                select(User.name, ApiKey.begins)
                .join(ApiKey, ApiKey.user_id == User.id)
                .where(ApiKey.organisation_id == tenant.id, ApiKey.user_id == key_id)
            )
        ).one_or_none()
        if found is None:
            raise not_found()
        # Takes the key along. Its user stays, for its name in the history.
        await db.execute(
            delete(Membership).where(
                Membership.organisation_id == tenant.id, Membership.user_id == key_id
            )
        )
        tenant.record(db, "key.deleted", name=found.name, begins=found.begins)
