"""Setting up single sign-on. sso_sign_in.py signs people in with it.

Whoever controls the provider can sign in as anybody whose address is in one of the organisation's
domains. So only owners set it up, and only for domains that they have shown to be theirs.
"""

import contextlib
import logging
import re
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime, timedelta
from typing import Annotated, Self
from urllib.parse import urlsplit
from uuid import UUID

import dns.asyncresolver
import dns.exception
import dns.resolver
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, Request
from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Database
from chargeweave.models import (
    IdentityProvider,
    Membership,
    Organisation,
    OrganisationDomain,
    OwnRole,
    Session,
    SsoIdentity,
    User,
)
from chargeweave.oidc import Unreachable, discover
from chargeweave.organisations import OwnRoleName, RoleChoice, chosen_role, told
from chargeweave.permissions import Role
from chargeweave.problems import Problem, not_found, problems
from chargeweave.rate_limits import Limit, require
from chargeweave.tenancy import InOrganisation

log = logging.getLogger(__name__)

# Both make the server ask others.
CHECK_LIMIT = Limit("check-domain", tries=100, window=timedelta(days=1))
PROVIDER_LIMIT = Limit("set-provider", tries=50, window=timedelta(days=1))
MOST_DOMAINS = 20

# The texts that the DNS has under a name. OSError if it can't be asked.
type LookUp = Callable[[str], Awaitable[list[str]]]


async def look_up(name: str) -> list[str]:
    resolver = dns.asyncresolver.Resolver()
    try:
        found = await resolver.resolve(name, "TXT", lifetime=10)
    except dns.resolver.NXDOMAIN, dns.resolver.NoAnswer:
        return []
    except dns.exception.DNSException as error:
        raise OSError(f"the DNS gives no answer: {error}") from error
    return [b"".join(record.strings).decode(errors="replace") for record in found]


_LABEL = r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?"
_DOMAIN = re.compile(rf"({_LABEL}\.)+{_LABEL}")


def _domain(written: str) -> str:
    try:
        domain = written.rstrip(".").encode("idna").decode().lower()
    except UnicodeError as error:
        raise ValueError("not a domain") from error
    if not _DOMAIN.fullmatch(domain):
        raise ValueError("not a domain")
    return domain


def _issuer(url: str) -> str:
    try:
        parts = urlsplit(url)
        usable = bool(parts.hostname) and parts.port != 0
    except ValueError:
        usable = False
    if (
        not usable
        # Without TLS only if the server allows it, which it says when it is asked.
        or parts.scheme not in ("https", "http")
        or parts.username is not None
        or parts.query
        or parts.fragment
    ):
        raise ValueError("only an address without a user, a query or a fragment")
    return url


class NewDomain(BaseModel):
    domain: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=253), AfterValidator(_domain)
    ] = Field(description="What comes after the @ in people's addresses.")


class DomainOut(BaseModel):
    id: UUID
    domain: str
    proven_at: datetime | None
    record_name: str = Field(description="Where the DNS has to have the TXT record.")
    record_text: str = Field(description="What it has to say.")


class ProviderIn(BaseModel):
    issuer: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^\s*[\x21-\x7e]+\s*$"),
        AfterValidator(_issuer),
    ] = Field(description="Its address, to which `/.well-known/openid-configuration` is added.")
    client_id: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]
    client_secret: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
        | None
    ) = Field(None, description="Left out, it stays as it is, if the other two do too.")
    new_people: RoleChoice | None = Field(
        None,
        description="The role of people who come for the first time without an invitation, never"
        " owner. Without one they aren't let in.",
    )

    @model_validator(mode="after")
    def _no_owners(self) -> Self:
        if self.new_people and self.new_people.role == "owner":
            raise ValueError("nobody becomes an owner by signing in")
        return self


class NewPeopleOut(BaseModel):
    role: Role
    own_role: OwnRoleName | None = Field(description="Which one, if it is `own`.")


class ProviderOut(BaseModel):
    issuer: str
    client_id: str
    new_people: NewPeopleOut | None
    worked_at: datetime | None = Field(description="When somebody signed in with it first.")


class SsoOut(BaseModel):
    available: bool = Field(description="Whether this server is set up for it.")
    redirect_url: str = Field(description="What the provider has to allow as the way back.")
    provider: ProviderOut | None
    domains: list[DomainOut]
    required: bool
    left_out: list[str] = Field(
        description="Addresses of members who can't sign in with it, because their domain isn't"
        " one of the proven ones. Owners always have their password."
    )


class SsoRequired(BaseModel):
    required: bool


router = APIRouter(prefix="/organisations/{organisation_id}/sso", tags=["Organisations"])


def _vault(request: Request) -> Fernet:
    vault: Fernet | None = request.app.state.vault
    if vault is None:
        raise Problem(409, "no_sso", "This server isn't set up for single sign-on.")
    return vault


Vault = Annotated[Fernet, Depends(_vault)]


def redirect_url(web_url: str) -> str:
    return f"{web_url.rstrip('/')}/sso/callback"


@contextlib.asynccontextmanager
async def _as_owner(tenant: InOrganisation) -> AsyncIterator[AsyncSession]:
    async with tenant.may("organisation.manage", alone=True) as db:
        if tenant.role != "owner":
            raise Problem(403, "forbidden", "Only owners may do this.")
        yield db


@router.get(
    "",
    operation_id="getSso",
    summary="How single sign-on is set up (owners)",
    responses=problems(401, 403, 404, 422),
)
async def get_sso(request: Request, tenant: InOrganisation) -> SsoOut:
    async with _as_owner(tenant) as db:
        domains = list(
            await db.scalars(
                select(OrganisationDomain)
                .where(OrganisationDomain.organisation_id == tenant.id)
                .order_by(OrganisationDomain.domain)
            )
        )
        found = (
            await db.execute(
                select(IdentityProvider, OwnRole)
                .outerjoin(OwnRole, OwnRole.id == IdentityProvider.own_role_id)
                .where(IdentityProvider.organisation_id == tenant.id)
            )
        ).one_or_none()
        proven = [one.domain for one in domains if one.proven_at]
        left_out = await db.scalars(
            select(User.email)
            .join(Membership, Membership.user_id == User.id)
            .where(
                Membership.organisation_id == tenant.id,
                Membership.role != "owner",
                User.email.is_not(None),
                func.split_part(User.email, "@", 2).not_in(proven),
            )
            .order_by(User.email)
        )
        organisation = await db.get_one(Organisation, tenant.id)
        return SsoOut(
            available=request.app.state.vault is not None,
            redirect_url=redirect_url(request.app.state.web_url),
            provider=_provider(*found) if found else None,
            domains=[_described(one) for one in domains],
            required=organisation.sso_required,
            left_out=list(left_out),
        )


def _provider(provider: IdentityProvider, own: OwnRole | None) -> ProviderOut:
    new_people = provider.role and NewPeopleOut.model_validate(
        {"role": provider.role, "own_role": own and OwnRoleName(id=own.id, name=own.name)}
    )
    return ProviderOut(
        issuer=provider.issuer,
        client_id=provider.client_id,
        new_people=new_people or None,
        worked_at=provider.worked_at,
    )


def _described(one: OrganisationDomain) -> DomainOut:
    return DomainOut(
        id=one.id,
        domain=one.domain,
        proven_at=one.proven_at,
        record_name=f"_chargeweave.{one.domain}",
        record_text=f"chargeweave-proof={one.proof}",
    )


@router.post(
    "/domains",
    status_code=201,
    operation_id="addDomain",
    summary="Say that a domain is the organisation's (owners)",
    description="Until the DNS has shown it, it is good for nothing.",
    responses=problems(401, 403, 404, 409, 422),
)
async def add_domain(tenant: InOrganisation, body: NewDomain) -> DomainOut:
    async with _as_owner(tenant) as db:
        own = await db.scalars(
            select(OrganisationDomain.domain).where(OrganisationDomain.organisation_id == tenant.id)
        )
        have = set(own)
        if body.domain in have:
            raise Problem(409, "domain_known", "This domain is there already.")
        if len(have) >= MOST_DOMAINS:
            raise Problem(409, "too_many_domains", f"There can be at most {MOST_DOMAINS}.")
        new = OrganisationDomain(
            organisation_id=tenant.id, domain=body.domain, proof=secrets.token_urlsafe(24)
        )
        db.add(new)
        await db.flush()
        await db.refresh(new)
        tenant.record(db, "domain.added", domain=new.domain)
        return _described(new)


@router.post(
    "/domains/{domain_id}/check",
    status_code=204,
    operation_id="checkDomain",
    summary="Look whether the DNS shows that the domain is the organisation's (owners)",
    responses=problems(401, 403, 404, 409, 422, 429, 503),
)
async def check_domain(
    request: Request, tenant: InOrganisation, domain_id: UUID, sessions: Database
) -> None:
    async with _as_owner(tenant) as db:
        asked = _described(await _find(db, tenant.id, domain_id))
    if asked.proven_at:
        return
    await require(sessions, CHECK_LIMIT, str(tenant.id))
    ask: LookUp = request.app.state.look_up
    try:
        found = await ask(asked.record_name)
    except OSError as error:
        log.info("could not check %s: %r", asked.domain, error)
        raise Problem(503, "dns_unreachable", "The DNS gives no answer. Try again soon.") from error
    if asked.record_text not in (one.strip() for one in found):
        raise Problem(409, "not_proven", "The DNS doesn't have this record yet.")
    async with _as_owner(tenant) as db:
        one = await _find(db, tenant.id, domain_id)
        one.proven_at = func.now()
        try:
            await db.flush()
        except IntegrityError as error:
            raise Problem(
                409, "domain_taken", "Another organisation has shown that it is theirs."
            ) from error
        tenant.record(db, "domain.proven", domain=asked.domain)


@router.delete(
    "/domains/{domain_id}",
    status_code=204,
    operation_id="deleteDomain",
    summary="Take a domain away; its people can't sign in with the provider any more (owners)",
    responses=problems(401, 403, 404, 422),
)
async def delete_domain(tenant: InOrganisation, domain_id: UUID) -> None:
    async with _as_owner(tenant) as db:
        one = await _find(db, tenant.id, domain_id)
        await db.delete(one)
        tenant.record(db, "domain.deleted", domain=one.domain)


async def _find(db: AsyncSession, organisation_id: UUID, domain_id: UUID) -> OrganisationDomain:
    found = await db.scalar(
        select(OrganisationDomain).where(
            OrganisationDomain.organisation_id == organisation_id,
            OrganisationDomain.id == domain_id,
        )
    )
    if found is None:
        raise not_found()
    return found


@router.put(
    "/provider",
    status_code=204,
    operation_id="setIdentityProvider",
    summary="Say where people sign in (owners)",
    description="With another issuer, everybody is connected anew by their address, and whoever is"
    " signed in with the old one is signed out.",
    responses=problems(401, 403, 404, 409, 422, 429),
)
async def set_identity_provider(
    request: Request, tenant: InOrganisation, body: ProviderIn, vault: Vault, sessions: Database
) -> None:
    async with _as_owner(tenant):
        pass  # Nobody else makes the server ask.
    await require(sessions, PROVIDER_LIMIT, str(tenant.id))
    try:
        provider = await discover(body.issuer, private=request.app.state.private_providers)
    except Unreachable as error:
        log.info("the provider %s can't be used: %s", body.issuer, error)
        raise Problem(409, "provider_unusable", f"The provider can't be used: {error}") from error
    async with _as_owner(tenant) as db:
        own = await chosen_role(db, tenant.id, body.new_people) if body.new_people else None
        now = await db.get(IdentityProvider, tenant.id)
        same_issuer = now is not None and now.issuer == provider.issuer
        same = same_issuer and now is not None and now.client_id == body.client_id
        # The secret must not be sent to an address that it wasn't entered for.
        if body.client_secret is None and not same:
            raise Problem(409, "secret_needed", "Enter the client's secret again.")
        if now and not same_issuer:
            await _forget(db, tenant)
        if now is None:
            now = IdentityProvider(organisation_id=tenant.id)
            db.add(now)
        if not same:
            now.worked_at = None
        now.issuer, now.client_id = provider.issuer, body.client_id
        if body.client_secret is not None:
            now.client_secret = vault.encrypt(body.client_secret.encode())
        now.role = body.new_people.role if body.new_people else None
        now.own_role_id = own.id if own else None
        role = told("role", now.role, own) if now.role else {"role": "none"}
        tenant.record(db, "sso.changed", issuer=now.issuer, **role)


@router.delete(
    "/provider",
    status_code=204,
    operation_id="deleteIdentityProvider",
    summary="End single sign-on; people need a password again (owners)",
    responses=problems(401, 403, 404, 422),
)
async def delete_identity_provider(tenant: InOrganisation) -> None:
    async with _as_owner(tenant) as db:
        provider = await db.get(IdentityProvider, tenant.id)
        if provider is None:
            raise not_found()
        await _forget(db, tenant)
        await db.delete(provider)
        # Or nobody but the owners could get in.
        (await db.get_one(Organisation, tenant.id)).sso_required = False
        tenant.record(db, "sso.removed", issuer=provider.issuer)


async def _forget(db: AsyncSession, tenant: InOrganisation) -> None:
    await db.execute(delete(SsoIdentity).where(SsoIdentity.organisation_id == tenant.id))
    await db.execute(
        delete(Session).where(
            Session.sso_organisation_id == tenant.id,
            # Who is doing this can go on.
            Session.user_id != tenant.user.id,
        )
    )


@router.put(
    "/required",
    status_code=204,
    operation_id="requireSso",
    summary="Let members in only with single sign-on, or also with a password (owners)",
    description="Owners always get in with their password as well, and API keys with their key."
    " The others get 403 `sso_required`. Only once it has worked (409 `sso_not_tried`).",
    responses=problems(401, 403, 404, 409, 422),
)
async def require_sso(tenant: InOrganisation, body: SsoRequired) -> None:
    async with _as_owner(tenant) as db:
        organisation = await db.get_one(Organisation, tenant.id)
        if organisation.sso_required == body.required:
            return
        if body.required:
            provider = await db.get(IdentityProvider, tenant.id)
            if provider is None or provider.worked_at is None:
                raise Problem(409, "sso_not_tried", "Sign in with it once first.")
        organisation.sso_required = body.required
        tenant.record(db, "sso.required" if body.required else "sso.optional")
