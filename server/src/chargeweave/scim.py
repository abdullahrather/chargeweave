"""SCIM 2.0: an organisation's identity provider says who its members are.

The specification is RFC 7643 and 7644. There are only users, no groups. Somebody who is switched
off is no member any more, and with the membership go the sessions of single sign-on. It isn't in
the API's own description: providers follow SCIM's. sso.py makes the token.
"""

import copy
import json
import re
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated, Any, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, StringConstraints, ValidationError, field_validator
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Database, Sessions
from chargeweave.models import (
    IdentityProvider,
    Membership,
    OwnRole,
    ScimToken,
    ScimUser,
    User,
)
from chargeweave.organisations import another_owner, told
from chargeweave.problems import Problem
from chargeweave.security import hash_token
from chargeweave.sso_sign_in import account_of, name_of, proven_address, role_of_new
from chargeweave.tenancy import alone_in, enter, record

PREFIX = "/scim/v2"
_CORE = "urn:ietf:params:scim:schemas:core:2.0:"
USER = f"{_CORE}User"
_MESSAGES = "urn:ietf:params:scim:api:messages:2.0:"
MOST = 200


class ScimError(Exception):
    def __init__(self, status: int, detail: str, kind: str = "") -> None:
        self.status = status
        self.detail = detail
        self.kind = kind


def _answer(body: Any, status: int = 200, headers: dict[str, str] | None = None) -> Response:
    return JSONResponse(body, status, headers, media_type="application/scim+json")


class Route(APIRoute):
    """Says no the way SCIM wants it."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def careful(request: Request) -> Response:
            try:
                return await handle(request)
            except ScimError as error:
                status, detail, kind = error.status, error.detail, error.kind
            except RequestValidationError:
                status, detail, kind = 400, "The request can't be read.", "invalidSyntax"
            said = {"schemas": [f"{_MESSAGES}Error"], "status": str(status), "detail": detail}
            return _answer(said | ({"scimType": kind} if kind else {}), status)

        return careful


router = APIRouter(prefix=PREFIX, route_class=Route, include_in_schema=False)

# PostgreSQL can't keep a zero byte.
type _Text = Annotated[str, StringConstraints(max_length=1000, pattern=r"^[^\x00]*$")]


class _Name(BaseModel):
    formatted: _Text | None = None
    givenName: _Text | None = None
    familyName: _Text | None = None


class _Value(BaseModel):
    """One of several, such as an address."""

    value: _Text | None = None
    display: _Text | None = None
    type: _Text | None = None
    primary: bool | None = None


class _Wanted(BaseModel):
    """What we keep of a user. The rest is left out without a word, as SCIM allows."""

    userName: Annotated[
        str, StringConstraints(min_length=1, max_length=1000, pattern=r"^[^\x00]*$")
    ]
    externalId: _Text | None = None
    displayName: _Text | None = None
    name: _Name | None = None
    emails: list[_Value] = []
    roles: list[_Value] = []
    active: bool = True

    def email(self) -> str:
        """Some providers only say it as the name of the user."""
        said = [one for one in self.emails if one.value]
        chosen = next((one for one in said if one.primary), said[0] if said else None)
        return (chosen and chosen.value) or self.userName

    def full_name(self) -> str | None:
        name = self.name or _Name()
        both = " ".join(filter(None, (name.givenName, name.familyName)))
        return self.displayName or name.formatted or both or None

    def role(self) -> str | None:
        said = [one for one in self.roles if one.value]
        names = {one.value for one in said if one.primary} or {one.value for one in said}
        if len(names) > 1:
            raise ScimError(400, "Members have one role, so only one can be given.", "invalidValue")
        return names.pop() if names else None


_LISTS = ("emails", "roles")
# Names count the same in capital and small letters.
_NAMES = {name.lower(): name for model in (_Wanted, _Name, _Value) for name in model.model_fields}


def _named(resource: dict[str, Any]) -> dict[str, Any]:
    return {
        _NAMES.get(name.lower(), name): value
        for name, value in resource.items()
        if value is not None
    }


def _read(resource: dict[str, Any]) -> _Wanted:
    try:
        return _Wanted.model_validate(_named(resource))
    except ValidationError as error:
        where = ", ".join({".".join(map(str, one["loc"])) for one in error.errors()})
        raise ScimError(400, f"Missing or not valid: {where}", "invalidValue") from error


@dataclass(frozen=True)
class _Path:
    """Such as `emails[type eq "work"].value`."""

    attribute: str
    by: str | None
    wanted: str
    part: str | None


_PATH = re.compile(
    r'(?P<attribute>\w+)(?:\[\s*(?P<by>\w+)\s+eq\s+(?P<wanted>"[^"]*"|\w+)\s*\])?(?:\.(?P<part>\w+))?',
    re.IGNORECASE,
)


def _path(written: str) -> _Path | None:
    """None if it is about something that we don't keep."""
    if written.lower().startswith(f"{USER.lower()}:"):
        written = written[len(USER) + 1 :]
    if written.lower().startswith("urn:"):
        return None
    found = _PATH.fullmatch(written.strip())
    if found is None:
        raise ScimError(400, f"No such path: {written[:200]}", "invalidPath")
    attribute = _NAMES.get(found["attribute"].lower())
    if attribute not in _Wanted.model_fields:
        return None
    by, part = (one and _NAMES.get(one.lower(), one) for one in (found["by"], found["part"]))
    if (by and attribute not in _LISTS) or (part and attribute not in (*_LISTS, "name")):
        raise ScimError(400, f"No such path: {written[:200]}", "invalidPath")
    return _Path(attribute, by, (found["wanted"] or "").strip('"'), part)


def _chosen(items: list[dict[str, Any]], path: _Path) -> list[dict[str, Any]]:
    if path.by is None:
        return items
    return [one for one in items if str(one.get(path.by)).lower() == path.wanted.lower()]


def _put(user: dict[str, Any], path: _Path, value: Any, *, add: bool) -> None:
    if path.attribute not in _LISTS:
        if path.attribute == "name" and (path.part or isinstance(value, dict)):
            new = {path.part: value} if path.part else value
            user["name"] = user.get("name", {}) | new
        else:
            user[path.attribute] = value
        return
    items: list[dict[str, Any]] = user.setdefault(path.attribute, [])
    if path.by is None and path.part is None:
        new = [
            one if isinstance(one, dict) else {"value": one}
            for one in (value if isinstance(value, list) else [value])
        ]
        if not add:
            items.clear()
        if any(one.get("primary") for one in new):  # there is only one
            for one in items:
                one.pop("primary", None)
        items.extend(one for one in new if one not in items)
        return
    chosen = _chosen(items, path)
    if not chosen and path.by:
        chosen = [{path.by: path.wanted}]
        items.extend(chosen)
    for one in chosen:
        one.update({path.part: value} if path.part else value if isinstance(value, dict) else {})


def _take(user: dict[str, Any], path: _Path) -> None:
    if path.attribute in ("userName", "active"):
        raise ScimError(400, f"{path.attribute} can only be changed.", "mutability")
    if path.attribute in _LISTS:
        items = user.get(path.attribute, [])
        chosen = _chosen(items, path)
        if path.part:
            for one in chosen:
                one.pop(path.part, None)
        else:
            user[path.attribute] = [one for one in items if one not in chosen]
    elif path.part:
        user.get(path.attribute, {}).pop(path.part, None)
    else:
        user.pop(path.attribute, None)


def patched(resource: dict[str, Any], operations: Any) -> dict[str, Any]:
    user = copy.deepcopy(resource)
    if not isinstance(operations, list) or not all(isinstance(one, dict) for one in operations):
        raise ScimError(400, "There are no Operations.", "invalidSyntax")
    for operation in operations:
        # Microsoft writes them with a capital letter.
        kind = str(operation.get("op")).lower()
        written, value = operation.get("path"), operation.get("value")
        if kind not in ("add", "replace", "remove"):
            raise ScimError(400, "An operation is add, replace or remove.", "invalidSyntax")
        if kind == "remove":
            if not isinstance(written, str):
                raise ScimError(400, "Say what to remove.", "noTarget")
            if path := _path(written):
                _take(user, path)
            continue
        changes = {written: value} if written is not None else value
        if not isinstance(changes, dict) or not all(isinstance(one, str) for one in changes):
            raise ScimError(400, "Say what to change.", "invalidSyntax")
        for name, new in changes.items():
            if path := _path(name):
                _put(user, path, new, add=kind == "add")
    return user


@dataclass(frozen=True)
class Asking:
    organisation_id: UUID
    # Of whoever made the token, for the emails that new people get one day.
    locale: str


async def _who(request: Request, sessions: Database) -> Asking:
    kind, _, shown = request.headers.get("Authorization", "").partition(" ")
    unknown = ScimError(401, "This token is unknown or was replaced.")
    if kind.lower() != "bearer":
        raise unknown
    async with sessions.begin() as db:
        organisation_id: UUID | None = await db.scalar(
            select(func.find_scim(hash_token(shown.strip())))
        )
        if organisation_id is None:
            raise unknown
        await enter(db, organisation_id)
        a_minute_ago = func.now() - timedelta(minutes=1)
        await db.execute(
            update(ScimToken)
            .where(
                ScimToken.organisation_id == organisation_id,
                or_(ScimToken.last_used_at.is_(None), ScimToken.last_used_at < a_minute_ago),
            )
            .values(last_used_at=func.now())
        )
        locale = await db.scalar(
            select(User.locale)
            .join(ScimToken, ScimToken.created_by == User.id)
            .where(ScimToken.organisation_id == organisation_id)
        )
        return Asking(organisation_id, locale or "en")


Provider = Annotated[Asking, Depends(_who)]


def _shown(request: Request, user: ScimUser) -> dict[str, Any]:
    return {
        "schemas": [USER],
        "id": str(user.id),
        **user.resource,
        "meta": {
            "resourceType": "User",
            "created": user.created_at.isoformat(),
            "lastModified": user.changed_at.isoformat(),
            "location": f"{request.app.state.scim_url}/Users/{user.id}",
        },
    }


_FILTER = re.compile(r'\s*(\w+)\s+eq\s+("(?:[^"\\]|\\.)*")\s*', re.IGNORECASE)


class _Query(BaseModel):
    """What to look for, from the address or from a form of its own (`.search`)."""

    filter: str = ""
    startIndex: int = 1
    count: int = 100
    attributes: list[str] = []
    excludedAttributes: list[str] = []

    @field_validator("attributes", "excludedAttributes", mode="before")
    @classmethod
    def _apart(cls, written: Any) -> Any:
        return [one.strip() for one in written.split(",")] if isinstance(written, str) else written

    @classmethod
    def read(cls, said: Mapping[str, Any]) -> Self:
        try:
            return cls.model_validate(dict(said))
        except ValidationError as error:
            raise ScimError(400, "The query can't be read.", "invalidValue") from error

    def of(self, user: dict[str, Any]) -> dict[str, Any]:
        """The user with only what was asked for."""

        def names(written: list[str]) -> set[str]:
            return {path.attribute for one in written if one and (path := _path(one))}

        without = names(self.excludedAttributes)
        if any(self.attributes):
            without |= _Wanted.model_fields.keys() - names(self.attributes)
        return {name: value for name, value in user.items() if name not in without}


@router.get("/Users")
async def list_users(request: Request, provider: Provider, sessions: Database) -> Response:
    return await _list(request, provider, sessions, _Query.read(request.query_params))


# For those who don't want addresses of people in the logs of what is in between.
@router.post("/.search")
@router.post("/Users/.search")
async def search_users(
    request: Request, provider: Provider, sessions: Database, body: dict[str, Any]
) -> Response:
    return await _list(request, provider, sessions, _Query.read(body))


async def _list(request: Request, provider: Asking, sessions: Sessions, query: _Query) -> Response:
    where = [ScimUser.organisation_id == provider.organisation_id]
    if query.filter:
        found = _FILTER.fullmatch(query.filter)
        by = found[1].lower() if found else ""
        try:
            wanted = str(json.loads(found[2])).replace("\x00", "") if found else ""
        except ValueError:
            by = ""
        if by == "username":
            where.append(func.lower(ScimUser.user_name) == func.lower(wanted))
        elif by == "externalid":
            where.append(ScimUser.external_id == wanted)
        else:
            raise ScimError(400, "Only userName or externalId with eq.", "invalidFilter")
    first = min(max(query.startIndex, 1), 2**31)
    async with sessions.begin() as db:
        await enter(db, provider.organisation_id)
        total = await db.scalar(select(func.count()).select_from(ScimUser).where(*where))
        rows = await db.scalars(
            select(ScimUser)
            .where(*where)
            .order_by(ScimUser.id)
            .offset(first - 1)
            .limit(min(max(query.count, 0), MOST))
        )
        users = [query.of(_shown(request, one)) for one in rows]
    return _answer(
        {
            "schemas": [f"{_MESSAGES}ListResponse"],
            "totalResults": total,
            "startIndex": first,
            "itemsPerPage": len(users),
            "Resources": users,
        }
    )


@router.post("/Users")
async def add_user(
    request: Request, provider: Provider, sessions: Database, body: dict[str, Any]
) -> Response:
    async with sessions.begin() as db:
        await alone_in(db, provider.organisation_id)
        await enter(db, provider.organisation_id)
        user = ScimUser(organisation_id=provider.organisation_id)
        await _save(db, provider, user, _read(body))
        shown = _shown(request, user)
    return _answer(shown, 201, {"Location": shown["meta"]["location"]})


@router.get("/Users/{user_id}")
async def get_user(
    request: Request, provider: Provider, sessions: Database, user_id: str
) -> Response:
    query = _Query.read(request.query_params)
    async with sessions.begin() as db:
        await enter(db, provider.organisation_id)
        return _answer(query.of(_shown(request, await _find(db, provider, user_id))))


@router.put("/Users/{user_id}")
async def replace_user(
    request: Request, provider: Provider, sessions: Database, user_id: str, body: dict[str, Any]
) -> Response:
    async with sessions.begin() as db:
        await alone_in(db, provider.organisation_id)
        await enter(db, provider.organisation_id)
        user = await _find(db, provider, user_id)
        # Nobody who is switched off is switched on because it wasn't said.
        wanted = _read({"active": user.resource["active"]} | _named(body))
        await _save(db, provider, user, wanted)
        return _answer(_shown(request, user))


@router.patch("/Users/{user_id}")
async def change_user(
    request: Request, provider: Provider, sessions: Database, user_id: str, body: dict[str, Any]
) -> Response:
    operations = next((body[name] for name in body if name.lower() == "operations"), None)
    async with sessions.begin() as db:
        await alone_in(db, provider.organisation_id)
        await enter(db, provider.organisation_id)
        user = await _find(db, provider, user_id)
        await _save(db, provider, user, _read(patched(user.resource, operations)))
        return _answer(_shown(request, user))


@router.delete("/Users/{user_id}", status_code=204)
async def delete_user(provider: Provider, sessions: Database, user_id: str) -> Response:
    async with sessions.begin() as db:
        await alone_in(db, provider.organisation_id)
        await enter(db, provider.organisation_id)
        user = await _find(db, provider, user_id)
        await _take_out(db, provider, user)
        await db.delete(user)
    return Response(status_code=204)


async def _find(db: AsyncSession, provider: Asking, user_id: str) -> ScimUser:
    unknown = ScimError(404, "There is no such user.")
    try:
        wanted = UUID(user_id)
    except ValueError as error:
        raise unknown from error
    found = await db.scalar(
        select(ScimUser).where(
            ScimUser.organisation_id == provider.organisation_id, ScimUser.id == wanted
        )
    )
    if found is None:
        raise unknown
    return found


async def _save(db: AsyncSession, provider: Asking, user: ScimUser, wanted: _Wanted) -> None:
    organisation_id = provider.organisation_id
    taken = await db.scalar(
        select(ScimUser.id).where(
            ScimUser.organisation_id == organisation_id,
            func.lower(ScimUser.user_name) == func.lower(wanted.userName),
            ScimUser.id.is_distinct_from(user.id),
        )
    )
    if taken:
        raise ScimError(409, "There is a user with this userName already.", "uniqueness")
    if wanted.active:
        await _let_in(db, provider, user, wanted)
    else:
        await _take_out(db, provider, user)
    user.user_name, user.external_id = wanted.userName, wanted.externalId
    user.resource = wanted.model_dump(exclude_none=True)
    user.changed_at = func.now()
    db.add(user)
    await db.flush()
    await db.refresh(user)


async def _let_in(db: AsyncSession, provider: Asking, user: ScimUser, wanted: _Wanted) -> None:
    organisation_id = provider.organisation_id
    role = await _role(db, organisation_id, wanted)
    member = await _membership(db, organisation_id, user.user_id)
    if member is None:
        try:
            email = await proven_address(db, organisation_id, wanted.email())
        except Problem as problem:
            raise ScimError(
                400, "The address isn't in one of the organisation's domains.", "invalidValue"
            ) from problem
        if user.user_id is None:
            name = name_of(wanted.full_name(), email)
            account = await account_of(db, email, name, provider.locale)
            other = await db.scalar(
                select(ScimUser.id).where(
                    ScimUser.organisation_id == organisation_id, ScimUser.user_id == account.id
                )
            )
            if other:
                raise ScimError(409, "Another user has this address already.", "uniqueness")
            user.user_id = account.id
            member = await _membership(db, organisation_id, account.id)
    if member is None:
        settings = await db.get(IdentityProvider, organisation_id)
        # An invitation is used up, also if the provider says another role.
        usual = await role_of_new(db, organisation_id, settings, email)
        if role is None and usual is None:
            raise ScimError(
                400, "Give a role, or choose one for new people in Chargeweave.", "invalidValue"
            )
        if role is None and usual is not None:
            own = await db.get(OwnRole, usual[1]) if usual[1] else None
            role = usual[0], own
        assert role  # noqa: S101
        db.add(
            Membership(
                organisation_id=organisation_id,
                user_id=user.user_id,
                role=role[0],
                own_role_id=role[1].id if role[1] else None,
            )
        )
        record(db, organisation_id, None, "directory.added", email=email, **told("role", *role))
        return
    # Owners are made by owners only, and aren't made anything else from outside either.
    if role is None or member.role == "owner":
        return
    name, own = role
    if (member.role, member.own_role_id) == (name, own.id if own else None):
        return
    had = await db.get(OwnRole, member.own_role_id) if member.own_role_id else None
    details = told("before", member.role, had) | told("after", name, own)
    member.role, member.own_role_id = name, own.id if own else None
    address = await _address(db, member)
    record(db, organisation_id, None, "directory.role_changed", email=address, **details)


async def _take_out(db: AsyncSession, provider: Asking, user: ScimUser) -> None:
    member = await _membership(db, provider.organisation_id, user.user_id)
    if member is None:
        return
    if member.role == "owner" and not await another_owner(db, provider.organisation_id):
        raise ScimError(409, "The organisation's last owner can't be taken out.", "mutability")
    address = await _address(db, member)
    record(db, provider.organisation_id, None, "directory.removed", email=address)
    await db.delete(member)
    await db.flush()


async def _membership(
    db: AsyncSession, organisation_id: UUID, user_id: UUID | None
) -> Membership | None:
    return await db.get(Membership, (organisation_id, user_id)) if user_id else None


async def _address(db: AsyncSession, member: Membership) -> str:
    return (await db.get_one(User, member.user_id)).email or ""


async def _role(
    db: AsyncSession, organisation_id: UUID, wanted: _Wanted
) -> tuple[str, OwnRole | None] | None:
    name = wanted.role()
    if name is None:
        return None
    if name.lower() in ("operator", "technician", "viewer"):
        return name.lower(), None
    own = await db.scalar(
        select(OwnRole).where(
            OwnRole.organisation_id == organisation_id, func.lower(OwnRole.name) == name.lower()
        )
    )
    if own is None:
        raise ScimError(400, f"There is no role {name[:100]!r} to give.", "invalidValue")
    return "own", own


@router.get("/ServiceProviderConfig")
async def get_config(provider: Provider) -> Response:
    no = {"supported": False}
    return _answer(
        {
            "schemas": [f"{_CORE}ServiceProviderConfig"],
            "patch": {"supported": True},
            "bulk": no | {"maxOperations": 0, "maxPayloadSize": 0},
            "filter": {"supported": True, "maxResults": MOST},
            "changePassword": no,
            "sort": no,
            "etag": no,
            "authenticationSchemes": [
                {
                    "type": "oauthbearertoken",
                    "name": "Token",
                    "description": "The one from the organisation's settings.",
                }
            ],
        }
    )


def _attribute(name: str, kind: str = "string", **more: Any) -> dict[str, Any]:
    usual = {
        "name": name,
        "type": kind,
        "multiValued": False,
        "description": "",
        "required": False,
        "mutability": "readWrite",
        "returned": "default",
    }
    if kind == "string":
        usual |= {"caseExact": False, "uniqueness": "none"}
    return usual | more


_SEVERAL = [
    _attribute("value"),
    _attribute("display"),
    _attribute("type"),
    _attribute("primary", "boolean"),
]
_USER_SCHEMA: dict[str, Any] = {
    "schemas": [f"{_CORE}Schema"],
    "id": USER,
    "name": "User",
    "description": "A member of the organisation",
    "attributes": [
        _attribute("userName", required=True, uniqueness="server"),
        _attribute("displayName"),
        _attribute(
            "name",
            "complex",
            subAttributes=[_attribute(name) for name in _Name.model_fields],
        ),
        _attribute("emails", "complex", multiValued=True, subAttributes=_SEVERAL),
        _attribute("roles", "complex", multiValued=True, subAttributes=_SEVERAL),
        _attribute("active", "boolean"),
    ],
}
_USER_TYPE: dict[str, Any] = {
    "schemas": [f"{_CORE}ResourceType"],
    "id": "User",
    "name": "User",
    "endpoint": "/Users",
    "description": "A member of the organisation",
    "schema": USER,
}


def _described(request: Request, path: str, one: dict[str, Any]) -> dict[str, Any]:
    kind = one["schemas"][0].removeprefix(_CORE)
    location = f"{request.app.state.scim_url}/{path}/{one['id']}"
    return one | {"meta": {"resourceType": kind, "location": location}}


@router.get("/{path}")
@router.get("/{path}/{name}")
async def describe(request: Request, provider: Provider, path: str, name: str = "") -> Response:
    """What there is, for programs that ask before they begin."""
    one = {"Schemas": _USER_SCHEMA, "ResourceTypes": _USER_TYPE}.get(path)
    if one is None or name not in ("", one["id"]):
        raise ScimError(404, "There is nothing here.")
    shown = _described(request, path, one)
    if name:
        return _answer(shown)
    return _answer(
        {
            "schemas": [f"{_MESSAGES}ListResponse"],
            "totalResults": 1,
            "startIndex": 1,
            "itemsPerPage": 1,
            "Resources": [shown],
        }
    )
