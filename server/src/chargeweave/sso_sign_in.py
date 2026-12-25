"""Signing in with the accounts of one's organisation. sso.py sets it up."""

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from cryptography.fernet import Fernet
from fastapi import APIRouter, Request
from pydantic import BaseModel, EmailStr, Field, StringConstraints, TypeAdapter
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave import saml
from chargeweave.accounts import (
    Email,
    Line,
    Locale,
    Me,
    SignedIn,
    Token,
    limited,
    new_session,
)
from chargeweave.database import Database, Sessions
from chargeweave.models import (
    EmailToken,
    IdentityProvider,
    Invitation,
    Membership,
    OrganisationDomain,
    OwnRole,
    ScimToken,
    Session,
    SsoIdentity,
    SsoSignIn,
    User,
)
from chargeweave.oidc import Client, NotProven, Secrets, Unreachable, discover
from chargeweave.organisations import told
from chargeweave.problems import Problem, problems
from chargeweave.security import hash_token, new_token
from chargeweave.sso import redirect_url, saml_url
from chargeweave.tenancy import alone_in, enter, record

log = logging.getLogger(__name__)

SIGN_IN_LIFETIME = timedelta(minutes=10)
# Then the provider is asked again whether the person still belongs there.
SESSION_LIFETIME = timedelta(hours=12)


# At the end of the state, for the website, which knows nothing else of a sign-in that an app began.
FOR_APP = ".app"


class StartSso(BaseModel):
    email: Email
    locale: Locale = Field(description="For emails, if it makes a new account.")
    app: bool = Field(
        False,
        description="Whether the technician app asks. The website then leads the browser back to"
        " it. Another app that gets hold of the code can't use it without the browser_token.",
    )


class StartedSso(BaseModel):
    url: str = Field(description="Where the browser goes to sign in.")
    browser_token: str = Field(
        description="Keep it in this browser until it comes back. It shows that whoever comes"
        " back is who went there."
    )


class FinishSso(BaseModel):
    state: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    code: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
    browser_token: Token
    device_name: Line = ""


class SamlAnswer(BaseModel):
    """What the provider had the browser send, as a form."""

    saml_response: Annotated[str, StringConstraints(min_length=1, max_length=1_000_000)]
    relay_state: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class SamlCode(BaseModel):
    code: str = Field(description="For `finishSso`, together with the relay_state as the state.")


router = APIRouter(tags=["Accounts"])


def _failed() -> Problem:
    return Problem(400, "sso_failed", "Signing in didn't work. Try again.")


def _unreachable() -> Problem:
    return Problem(503, "sso_unreachable", "The organisation's provider can't be used now.")


@router.post(
    "/auth/sso",
    operation_id="startSso",
    summary="Where to sign in with the accounts of one's organisation",
    description="404 `sso_unknown` if there is no such way for the address.",
    responses=problems(404, 422, 429, 503),
    dependencies=limited,
)
async def start_sso(body: StartSso, request: Request, sessions: Database) -> StartedSso:
    vault: Fernet | None = request.app.state.vault
    unknown = Problem(404, "sso_unknown", "There is no single sign-on for this address.")
    if vault is None:
        raise unknown
    async with sessions.begin() as db:
        organisation_id: UUID | None = await db.scalar(
            select(func.find_sso(_domain_of(body.email)))
        )
        if organisation_id is None:
            raise unknown
        await enter(db, organisation_id)
        settings = await db.get_one(IdentityProvider, organisation_id)
    own = Secrets.new()
    secret, _ = new_token()
    # Begins with the organisation, because only it may see its sign-ins.
    state = f"{organisation_id.hex}.{secret}{FOR_APP if body.app else ''}"
    browser_token, browser_hash = new_token()
    nonce = own.nonce
    verifier: str | None = own.verifier
    try:
        if settings.kind == "saml":
            nonce, verifier = saml.new_request_id(), None
            here = saml_url(request.app.state.web_url)
            url = (await _saml(settings, request)).address(here, nonce, state)
        else:
            provider = await discover(settings.issuer, private=request.app.state.private_providers)
            url = provider.address(_client(settings, vault, request), state, own, body.email)
    except Unreachable as error:
        log.warning("the provider %s can't be used: %s", settings.issuer, error)
        raise _unreachable() from error
    async with sessions.begin() as db:
        await enter(db, organisation_id)
        db.add(
            SsoSignIn(
                state_hash=hash_token(state),
                organisation_id=organisation_id,
                browser_hash=browser_hash,
                nonce=nonce,
                verifier=verifier,
                locale=body.locale,
                expires_at=datetime.now(UTC) + SIGN_IN_LIFETIME,
            )
        )
    return StartedSso(url=url, browser_token=browser_token)


async def _saml(settings: IdentityProvider, request: Request) -> saml.Provider:
    provider = await saml.load(
        settings.metadata_url,
        settings.metadata_text,
        private=request.app.state.private_providers,
    )
    # An owner has to say so if it is another one now.
    if provider.entity_id != settings.issuer:
        raise Unreachable(f"it calls itself {provider.entity_id[:200]!r}")
    return provider


@router.post(
    "/auth/sso/saml",
    operation_id="takeSamlAnswer",
    summary="Give what a SAML provider sent for a code to finish with",
    description="Providers send it from their own website, and then browsers keep back what shows"
    " that they are who went there. So this signs nobody in yet.",
    responses=problems(400, 422, 429, 503),
    dependencies=limited,
)
async def take_saml_answer(body: SamlAnswer, request: Request, sessions: Database) -> SamlCode:
    organisation_id = _organisation_of(body.relay_state)
    this = (
        SsoSignIn.organisation_id == organisation_id,
        SsoSignIn.state_hash == hash_token(body.relay_state),
        SsoSignIn.expires_at > func.now(),
        SsoSignIn.code_hash.is_(None),
    )
    async with sessions.begin() as db:
        await enter(db, organisation_id)
        started = await db.scalar(select(SsoSignIn).where(*this))
        settings = await db.get(IdentityProvider, organisation_id)
    if started is None or settings is None or settings.kind != "saml":
        raise _failed()
    try:
        provider = await _saml(settings, request)
        here = saml_url(request.app.state.web_url)
        claims = provider.who(here, started.nonce, body.saml_response)
    except Unreachable as error:
        log.warning("the provider %s can't be used: %s", settings.issuer, error)
        raise _unreachable() from error
    except NotProven as error:
        log.warning("a sign-in with %s was refused: %s", settings.issuer, error)
        raise _failed() from error
    code, code_hash = new_token()
    async with sessions.begin() as db:
        await enter(db, organisation_id)
        kept = await db.scalar(
            update(SsoSignIn)
            .where(*this)
            .values(code_hash=code_hash, claims=claims)
            .returning(SsoSignIn.state_hash)
        )
        if kept is None:
            raise _failed()
    return SamlCode(code=code)


@router.post(
    "/auth/sso/finish",
    operation_id="finishSso",
    summary="Sign in with what the provider gave the browser, and get a token",
    description="The token is good for 12 hours.",
    responses=problems(400, 403, 409, 422, 429, 503),
    dependencies=limited,
)
async def finish_sso(body: FinishSso, request: Request, sessions: Database) -> SignedIn:
    vault: Fernet | None = request.app.state.vault
    if vault is None:
        raise _failed()
    started, settings = await _use(sessions, body)
    try:
        if started.verifier is None:  # with SAML, the provider has said it already
            if started.claims is None or started.code_hash != hash_token(body.code):
                raise NotProven("the code isn't the one that was given out")
            claims = started.claims
        else:
            private = request.app.state.private_providers
            provider = await discover(settings.issuer, private=private)
            claims = await provider.who(
                _client(settings, vault, request),
                body.code,
                Secrets(started.nonce, started.verifier),
            )
    except Unreachable as error:
        log.warning("the provider %s can't be used: %s", settings.issuer, error)
        raise _unreachable() from error
    except NotProven as error:
        log.warning("a sign-in with %s was refused: %s", settings.issuer, error)
        raise _failed() from error

    organisation_id = started.organisation_id
    async with sessions.begin() as db:
        await alone_in(db, organisation_id)
        await enter(db, organisation_id)
        # It may have been changed or removed while we asked.
        still = await db.scalar(
            select(IdentityProvider).where(
                IdentityProvider.organisation_id == organisation_id,
                IdentityProvider.kind == ("saml" if started.verifier is None else "oidc"),
                IdentityProvider.issuer == settings.issuer,
                IdentityProvider.client_id == settings.client_id,
            )
        )
        if still is None:
            raise _failed()
        user = await _person(db, still, claims, started.locale)
        token, session = new_session(user.id, body.device_name, SESSION_LIFETIME)
        session.sso_organisation_id = organisation_id
        db.add(session)
        if still.worked_at is None:
            still.worked_at = datetime.now(UTC)
        return SignedIn(token=token, expires_at=session.expires_at, user=Me.of(user))


def _organisation_of(state: str) -> UUID:
    try:
        return UUID(hex=state.partition(".")[0])
    except ValueError as error:
        raise _failed() from error


async def _use(sessions: Sessions, body: FinishSso) -> tuple[SsoSignIn, IdentityProvider]:
    """What was kept when it began, and where. It is good once, and only in the same browser."""
    organisation_id = _organisation_of(body.state)
    async with sessions.begin() as db:
        await enter(db, organisation_id)
        started = await db.scalar(
            delete(SsoSignIn)
            .where(
                SsoSignIn.organisation_id == organisation_id,
                SsoSignIn.state_hash == hash_token(body.state),
                SsoSignIn.browser_hash == hash_token(body.browser_token),
                SsoSignIn.expires_at > func.now(),
            )
            .returning(SsoSignIn)
        )
        settings = await db.get(IdentityProvider, organisation_id)
        if started is None or settings is None:
            raise _failed()
        return started, settings


def _client(settings: IdentityProvider, vault: Fernet, request: Request) -> Client:
    if settings.client_id is None or settings.client_secret is None:
        raise Unreachable("it isn't set up for OpenID Connect any more")
    return Client(
        id=settings.client_id,
        secret=vault.decrypt(settings.client_secret).decode(),
        redirect_url=redirect_url(request.app.state.web_url),
    )


def _domain_of(email: str) -> str:
    return email.rpartition("@")[2]


async def _person(
    db: AsyncSession, provider: IdentityProvider, claims: dict[str, Any], locale: str
) -> User:
    """Whose account it is. People who come for the first time are found by their address."""
    organisation_id = provider.organisation_id
    known = await db.scalar(
        select(User)
        .join(SsoIdentity, SsoIdentity.user_id == User.id)
        .where(SsoIdentity.organisation_id == organisation_id, SsoIdentity.subject == claims["sub"])
    )
    if known:
        return known

    email = await _address(db, organisation_id, claims)
    member = (
        await db.execute(
            select(User.id, SsoIdentity.subject)
            .join(Membership, Membership.user_id == User.id)
            .outerjoin(
                SsoIdentity,
                (SsoIdentity.organisation_id == Membership.organisation_id)
                & (SsoIdentity.user_id == User.id),
            )
            .where(Membership.organisation_id == organisation_id, User.email == email)
        )
    ).one_or_none()
    if member and member.subject is not None:
        # An address that was given to somebody else, who must not get into the old account.
        raise Problem(
            409, "sso_other_person", "Somebody else has signed in with this address before."
        )
    if member is None:
        # With SCIM, the provider says beforehand who belongs to the organisation.
        by_scim = await db.get(ScimToken, organisation_id)
        gets = await role_of_new(db, organisation_id, None if by_scim else provider, email)
        if gets is None:
            raise Problem(403, "sso_not_member", "Ask an owner of the organisation to invite you.")
        role, own_role_id = gets
        user = await account_of(db, email, name_of(claims.get("name"), email), locale)
        db.add(
            Membership(
                organisation_id=organisation_id, user_id=user.id, role=role, own_role_id=own_role_id
            )
        )
        await db.flush()
        own = await db.get(OwnRole, own_role_id) if own_role_id else None
        details = told("role", role, own)
        record(db, organisation_id, user.id, "member.joined", email=email, **details)
    else:
        user = await account_of(db, email, name_of(claims.get("name"), email), locale)
    db.add(SsoIdentity(organisation_id=organisation_id, subject=claims["sub"], user_id=user.id))
    return user


async def _address(db: AsyncSession, organisation_id: UUID, claims: dict[str, Any]) -> str:
    # Some say it as a text.
    verified = str(claims.get("email_verified", True)).lower() == "true"
    return await proven_address(db, organisation_id, claims.get("email") if verified else None)


async def proven_address(db: AsyncSession, organisation_id: UUID, said: Any) -> str:
    """The provider is only believed for the domains that the organisation has shown to be its."""
    wrong = Problem(403, "sso_wrong_address", "The provider gave no address in one of the domains.")
    try:
        email = TypeAdapter(EmailStr).validate_python(said).strip().lower()
    except ValueError as error:
        raise wrong from error
    proven = await db.scalar(
        select(OrganisationDomain.id).where(
            OrganisationDomain.organisation_id == organisation_id,
            OrganisationDomain.domain == _domain_of(email),
            OrganisationDomain.proven_at.is_not(None),
        )
    )
    if proven is None:
        raise wrong
    return email


async def role_of_new(
    db: AsyncSession, organisation_id: UUID, provider: IdentityProvider | None, email: str
) -> tuple[str, UUID | None] | None:
    """What they were invited to, or else what everybody new gets."""
    invited = (
        await db.execute(
            delete(Invitation)
            .where(
                Invitation.organisation_id == organisation_id,
                Invitation.email == email,
                Invitation.expires_at > func.now(),
            )
            .returning(Invitation.role, Invitation.own_role_id)
        )
    ).one_or_none()
    if invited:
        return invited.role, invited.own_role_id
    if provider is None or provider.role is None:
        return None
    return provider.role, provider.own_role_id


async def account_of(db: AsyncSession, email: str, name: str, locale: str) -> User:
    await db.execute(
        insert(User)
        .values(email=email, name=name, locale=locale, email_verified_at=func.now())
        .on_conflict_do_nothing(index_elements=[User.email])
    )
    user = await db.scalar(select(User).where(User.email == email).with_for_update())
    assert user  # noqa: S101  # accounts aren't deleted
    if user.email_verified_at is None:
        # Anybody can have made it with this address, and would know its password.
        await db.execute(delete(Session).where(Session.user_id == user.id))
        await db.execute(delete(EmailToken).where(EmailToken.user_id == user.id))
        await db.execute(
            update(User)
            .where(User.id == user.id)
            .values(password_hash=None, name=name, email_verified_at=func.now())
        )
        await db.refresh(user)
    return user


def name_of(said: Any, email: str) -> str:
    clean = re.sub(r"[\x00-\x1f\x7f]", " ", said).strip()[:100] if isinstance(said, str) else ""
    return clean or email.partition("@")[0][:100]
