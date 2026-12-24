"""Passkeys: signing in with the phone, the computer or a security key instead of a password.

The specification is WebAuthn (https://www.w3.org/TR/webauthn-3/). The browser only signs for the
website it was made for, so a passkey can't be given away to a copy of the website. It always
checks who is there, by fingerprint, face or PIN, so it is worth both a password and a second
factor.
"""

import json
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit
from uuid import UUID

import webauthn
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from chargeweave.accounts import (
    SIGN_IN_LIMIT,
    AccountMails,
    CurrentSession,
    Line,
    Me,
    RequireSignIn,
    SignedIn,
    limited,
    new_session,
)
from chargeweave.database import Database
from chargeweave.models import Passkey, PasskeyChallenge, Session, User
from chargeweave.problems import Problem, not_found, problems
from chargeweave.rate_limits import require
from chargeweave.security import hash_token, password_matches

log = logging.getLogger(__name__)

# So long after signing in, or saying again who they are, a person can change how they sign in.
CONFIRMED_FOR = timedelta(minutes=10)
CHALLENGE_LIFETIME = timedelta(minutes=5)
MOST = 20

type Purpose = Literal["add", "sign_in", "confirm"]


class Asked(BaseModel):
    options: dict[str, Any] = Field(
        description="For parseCreationOptionsFromJSON or parseRequestOptionsFromJSON of the"
        " browser's PublicKeyCredential."
    )


class Answered(BaseModel):
    credential: dict[str, Any] = Field(description="What toJSON of the browser's credential gives.")


class PasskeySignIn(Answered):
    device_name: Line = ""


class NewPasskey(Answered):
    name: Annotated[Line, Field(min_length=1)] = Field(description="Such as Work laptop.")


class PasskeyOut(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None


class Confirmation(BaseModel):
    """One of both."""

    password: Annotated[str, StringConstraints(min_length=1, max_length=128)] | None = None
    credential: dict[str, Any] | None = Field(
        default=None, description="From a passkey, for options of /me/confirm-options."
    )

    @model_validator(mode="after")
    def _one(self) -> Self:
        if (self.password is None) == (self.credential is None):
            raise ValueError("either a password or a credential")
        return self


class Website:
    """Whom passkeys are made for."""

    def __init__(self, url: str) -> None:
        parts = urlsplit(url)
        self.origin = f"{parts.scheme}://{parts.netloc}"
        self.id = parts.hostname or ""


def _website(request: Request) -> Website:
    return Website(request.app.state.web_url)


OfWebsite = Annotated[Website, Depends(_website)]


async def _confirmed(current: RequireSignIn, sessions: Database) -> CurrentSession:
    async with sessions() as db:
        recent = await db.scalar(
            select(Session.confirmed_at > func.now() - CONFIRMED_FOR).where(
                Session.token_hash == current.token_hash
            )
        )
    if not recent:
        raise Problem(403, "confirm_first", "Say again who you are first.")
    return current


# Whoever finds an open browser can't make a way in for themselves, or take the owner's away.
RequireConfirmed = Annotated[CurrentSession, Depends(_confirmed)]

router = APIRouter(tags=["Accounts"])


@router.post(
    "/auth/passkey-options",
    operation_id="askForPasskey",
    summary="What the browser needs to sign in with a passkey",
    responses=problems(429),
    dependencies=limited,
)
async def ask_for_passkey(website: OfWebsite, sessions: Database) -> Asked:
    async with sessions.begin() as db:
        return _ask(db, website, "sign_in", None, [])


@router.post(
    "/auth/passkey",
    operation_id="signInWithPasskey",
    summary="Sign in with a passkey and get a token",
    responses=problems(401, 422, 429),
    dependencies=limited,
)
async def sign_in_with_passkey(
    body: PasskeySignIn, website: OfWebsite, sessions: Database
) -> SignedIn:
    async with sessions.begin() as db:
        user = await _check(db, website, "sign_in", None, body.credential)
        token, session = new_session(user.id, body.device_name)
        db.add(session)
    return SignedIn(token=token, expires_at=session.expires_at, user=Me.of(user))


@router.post(
    "/me/confirm-options",
    operation_id="askToConfirm",
    summary="What the browser needs to say again with a passkey who is there",
    responses=problems(401),
)
async def ask_to_confirm(current: RequireSignIn, website: OfWebsite, sessions: Database) -> Asked:
    async with sessions.begin() as db:
        own = list(await db.scalars(_ids_of(current.user.id)))
        return _ask(db, website, "confirm", current.user.id, own)


@router.post(
    "/me/confirm",
    status_code=204,
    operation_id="confirm",
    summary="Say again who you are, with the password or a passkey",
    description="Good for 10 minutes of changing how one signs in.",
    responses=problems(401, 403, 422, 429),
)
async def confirm(
    body: Confirmation, current: RequireSignIn, website: OfWebsite, sessions: Database
) -> None:
    user_id = current.user.id
    await require(sessions, SIGN_IN_LIMIT, f"confirm:{user_id}")
    if body.password is not None:
        async with sessions() as db:
            password_hash = await db.scalar(select(User.password_hash).where(User.id == user_id))
        if not await password_matches(password_hash, body.password):
            raise Problem(403, "invalid_credentials", "The password is wrong.")
    async with sessions.begin() as db:
        if body.credential is not None:
            await _check(db, website, "confirm", user_id, body.credential)
        await db.execute(
            update(Session)
            .where(Session.token_hash == current.token_hash)
            .values(confirmed_at=func.now())
        )


@router.get(
    "/me/passkeys",
    operation_id="listPasskeys",
    summary="Your passkeys",
    responses=problems(401),
)
async def list_passkeys(current: RequireSignIn, sessions: Database) -> list[PasskeyOut]:
    async with sessions() as db:
        found = await db.scalars(
            select(Passkey).where(Passkey.user_id == current.user.id).order_by(Passkey.id)
        )
        return [PasskeyOut.model_validate(one, from_attributes=True) for one in found]


@router.post(
    "/me/passkey-options",
    operation_id="askForNewPasskey",
    summary="What the browser needs to make a passkey",
    description="Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`.",
    responses=problems(401, 403),
)
async def ask_for_new_passkey(
    current: RequireConfirmed, website: OfWebsite, sessions: Database
) -> Asked:
    user = current.user
    async with sessions.begin() as db:
        own = await db.scalars(_ids_of(user.id))
        options = webauthn.generate_registration_options(
            rp_id=website.id,
            rp_name="Chargeweave",
            user_id=user.id.bytes,
            user_name=user.email,
            user_display_name=user.name,
            challenge=_challenge(db, "add", user.id),
            exclude_credentials=[PublicKeyCredentialDescriptor(id=one) for one in own],
            authenticator_selection=AuthenticatorSelectionCriteria(
                # So that nobody has to type their address to sign in.
                resident_key=ResidentKeyRequirement.REQUIRED,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
        )
        return Asked(options=json.loads(webauthn.options_to_json(options)))


@router.post(
    "/me/passkeys",
    status_code=201,
    operation_id="addPasskey",
    summary="Add a passkey",
    description="Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`."
    " At most 20 (409 `too_many_passkeys`).",
    responses=problems(400, 401, 403, 409, 422),
)
async def add_passkey(
    body: NewPasskey,
    current: RequireConfirmed,
    website: OfWebsite,
    sessions: Database,
    mails: AccountMails,
) -> PasskeyOut:
    async with sessions.begin() as db:
        challenge = await _use_challenge(db, "add", current.user.id, body.credential)
        try:
            made = webauthn.verify_registration_response(
                credential=body.credential,
                expected_challenge=challenge,
                expected_rp_id=website.id,
                expected_origin=website.origin,
                require_user_verification=True,
            )
        except Exception as error:  # whatever is wrong with it, it comes from the browser
            log.info("a new passkey was refused: %r", error)
            raise _unusable() from error
        # Locked, so that two at the same time are counted one after the other.
        await db.execute(select(User.id).where(User.id == current.user.id).with_for_update())
        if len(list(await db.scalars(_ids_of(current.user.id)))) >= MOST:
            raise Problem(409, "too_many_passkeys", f"There can be at most {MOST}.")
        passkey = Passkey(
            credential_id=made.credential_id,
            user_id=current.user.id,
            public_key=made.credential_public_key,
            sign_count=made.sign_count,
            name=body.name,
        )
        db.add(passkey)
        try:
            await db.flush()
        except IntegrityError as error:  # an authenticator that says an id that is there already
            raise _unusable() from error
        await db.refresh(passkey)
        added = PasskeyOut.model_validate(passkey, from_attributes=True)
    mails.passkey_changed(current.user, body.name, added=True)
    return added


@router.delete(
    "/me/passkeys/{passkey_id}",
    status_code=204,
    operation_id="deletePasskey",
    summary="Delete a passkey; signing in with it isn't possible any more",
    description="Only within 10 minutes of signing in or `/me/confirm`, else 403 `confirm_first`.",
    responses=problems(401, 403, 404, 422),
)
async def delete_passkey(
    passkey_id: UUID, current: RequireConfirmed, sessions: Database, mails: AccountMails
) -> None:
    async with sessions.begin() as db:
        name = await db.scalar(
            delete(Passkey)
            .where(Passkey.id == passkey_id, Passkey.user_id == current.user.id)
            .returning(Passkey.name)
        )
        if name is None:
            raise not_found()
    mails.passkey_changed(current.user, name, added=False)


def _ids_of(user_id: UUID) -> Any:
    return select(Passkey.credential_id).where(Passkey.user_id == user_id)


def _unusable() -> Problem:
    return Problem(400, "invalid_passkey", "This passkey can't be used.")


def _challenge(db: AsyncSession, purpose: Purpose, user_id: UUID | None) -> bytes:
    """Something random that the browser signs. It is good once, so nobody can use an old answer."""
    challenge = secrets.token_urlsafe(32)
    db.add(
        PasskeyChallenge(
            challenge_hash=hash_token(challenge),
            purpose=purpose,
            user_id=user_id,
            expires_at=datetime.now(UTC) + CHALLENGE_LIFETIME,
        )
    )
    return challenge.encode()


async def _use_challenge(
    db: AsyncSession, purpose: Purpose, user_id: UUID | None, credential: dict[str, Any]
) -> bytes:
    """The one that the browser says it has signed, if we asked that."""
    try:
        said = json.loads(webauthn.base64url_to_bytes(credential["response"]["clientDataJSON"]))
        challenge = webauthn.base64url_to_bytes(said["challenge"])
        challenge_hash = hash_token(challenge.decode())
    except (ValueError, LookupError, TypeError, AttributeError) as error:
        raise _unusable() from error
    used = await db.scalar(
        delete(PasskeyChallenge)
        .where(
            PasskeyChallenge.challenge_hash == challenge_hash,
            PasskeyChallenge.purpose == purpose,
            PasskeyChallenge.user_id.is_not_distinct_from(user_id),
            PasskeyChallenge.expires_at > func.now(),
        )
        .returning(PasskeyChallenge.challenge_hash)
    )
    if used is None:
        raise _unusable()
    return challenge


def _ask(
    db: AsyncSession, website: Website, purpose: Purpose, user_id: UUID | None, own: list[bytes]
) -> Asked:
    options = webauthn.generate_authentication_options(
        rp_id=website.id,
        challenge=_challenge(db, purpose, user_id),
        allow_credentials=[PublicKeyCredentialDescriptor(id=one) for one in own],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return Asked(options=json.loads(webauthn.options_to_json(options)))


async def _check(
    db: AsyncSession,
    website: Website,
    purpose: Purpose,
    user_id: UUID | None,
    credential: dict[str, Any],
) -> User:
    """Whose passkey it is. Refused if it isn't one of `user_id`, unless that is None."""
    status = 401 if user_id is None else 403
    wrong = Problem(status, "unknown_passkey", "This passkey isn't known here.")
    try:
        challenge = await _use_challenge(db, purpose, user_id, credential)
        credential_id = webauthn.base64url_to_bytes(credential["rawId"])
        handle = credential["response"].get("userHandle")
        said = UUID(bytes=webauthn.base64url_to_bytes(handle)) if handle else None
    except (Problem, ValueError, LookupError, TypeError, AttributeError) as error:
        raise wrong from error
    found = (
        await db.execute(
            select(Passkey, User)
            .join(User, User.id == Passkey.user_id)
            .where(Passkey.credential_id == credential_id)
            .with_for_update(of=Passkey)
        )
    ).one_or_none()
    if found is None:
        raise wrong
    passkey, user = found
    if user_id not in (None, user.id) or said not in (None, user.id):
        raise wrong
    try:
        answer = webauthn.verify_authentication_response(
            credential=credential,
            expected_challenge=challenge,
            expected_rp_id=website.id,
            expected_origin=website.origin,
            credential_public_key=passkey.public_key,
            credential_current_sign_count=passkey.sign_count,
            require_user_verification=True,
        )
    except Exception as error:  # whatever is wrong with it, it comes from the browser
        log.info("the passkey %s was refused: %r", passkey.id, error)
        raise wrong from error
    passkey.sign_count = answer.new_sign_count
    passkey.last_used_at = datetime.now(UTC)
    return user
