"""Signing up, signing in and out, and forgotten passwords.

No answer says whether an email address has an account. Whatever depends on that happens in the
background, so the time an answer takes doesn't say it either.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, BeforeValidator, EmailStr, Field, StringConstraints
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave import emails
from chargeweave.background import Background
from chargeweave.database import Database, Sessions
from chargeweave.mail import Mailer
from chargeweave.models import ApiKey, EmailToken, Session, User
from chargeweave.problems import Problem, problems, too_many_tries
from chargeweave.rate_limits import Limit, allow, network, require
from chargeweave.security import KEY_PREFIX, hash_password, hash_token, new_token, password_matches

SESSION_LIFETIME = timedelta(days=30)
VERIFY_LINK_LIFETIME = timedelta(hours=24)
RESET_LINK_LIFETIME = timedelta(hours=1)

# Per network address, whichever account is named: stops one password being tried on many accounts.
ACCOUNT_LIMIT = Limit("account", tries=50, window=timedelta(minutes=15))
# Per account and network address.
SIGN_IN_LIMIT = Limit("sign-in", tries=10, window=timedelta(minutes=15))
# Per email address and network address, so nobody can use up the emails of someone else.
EMAIL_LIMIT = Limit("email", tries=5, window=timedelta(hours=1))
# Per email address, wherever the requests come from: stops many networks flooding one inbox.
INBOX_LIMIT = Limit("inbox", tries=20, window=timedelta(hours=1))

type Purpose = Literal["verify_email", "reset_password"]
type Locale = Literal["en", "de"]


def _normalise(email: object) -> object:
    return email.strip().lower() if isinstance(email, str) else email


Email = Annotated[EmailStr, BeforeValidator(_normalise)]
NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=128)]
# One line of text: control characters have no place in it, and PostgreSQL refuses some.
Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[^\x00-\x1f\x7f]*$"),
]
Token = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class SignUp(BaseModel):
    email: Email
    password: NewPassword
    name: Annotated[Line, Field(min_length=1)]
    locale: Locale


class EmailOnly(BaseModel):
    email: Email


class TokenOnly(BaseModel):
    token: Token


class SignIn(BaseModel):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    device_name: Line = ""


class ResetPassword(BaseModel):
    token: Token
    password: NewPassword


class Caller(BaseModel):
    """A person, or a program with an API key."""

    id: UUID
    name: str
    locale: Locale


class Me(Caller):
    email: str

    @classmethod
    def of(cls, user: User) -> Me:
        return cls.model_validate(user, from_attributes=True)


class SignedIn(BaseModel):
    token: str
    expires_at: datetime
    user: Me


def new_session(
    user_id: UUID, device_name: str, lifetime: timedelta = SESSION_LIFETIME
) -> tuple[str, Session]:
    """The token for the person, and what to save."""
    token, token_hash = new_token()
    expires_at = (datetime.now(UTC) + lifetime).replace(microsecond=0)
    return token, Session(
        token_hash=token_hash, user_id=user_id, device_name=device_name, expires_at=expires_at
    )


async def may_email(sessions: Sessions, email: str, source: str) -> bool:
    # In this order: a network that is over its own limit no longer counts towards the inbox's.
    return await allow(sessions, EMAIL_LIMIT, f"{email}:{source}") and await allow(
        sessions, INBOX_LIMIT, email
    )


class AccountMail:
    """Emails people about their account, in the background."""

    def __init__(
        self, sessions: Sessions, mailer: Mailer, background: Background, web_url: str
    ) -> None:
        self._sessions = sessions
        self._mailer = mailer
        self._background = background
        self._web_url = web_url.rstrip("/")

    def signed_up(self, email: str, source: str, *, is_new: bool) -> None:
        self._background.run("sign-up email", self._signed_up(email, source, is_new))

    def verification_wanted(self, email: str) -> None:
        self._background.run("confirmation email", self._verification_wanted(email))

    def reset_wanted(self, email: str) -> None:
        self._background.run("password email", self._reset_wanted(email))

    def invited(self, email: str, inviter: Caller, organisation: str, token: str) -> None:
        self._background.run("invitation email", self._invited(email, inviter, organisation, token))

    def passkey_changed(self, user: Me, name: str, *, added: bool) -> None:
        mail = emails.passkey_changed(
            user.email, user.locale, user.name, name, self._web_url, added=added
        )
        self._background.run("passkey email", self._mailer.send(mail))

    def account_deleted(self, user: Me) -> None:
        mail = emails.account_deleted(user.email, user.locale, user.name)
        self._background.run("goodbye email", self._mailer.send(mail))

    def organisation_deleted(self, owner: Me, organisation: str, by: str) -> None:
        mail = emails.organisation_deleted(owner.email, owner.locale, owner.name, organisation, by)
        self._background.run("goodbye email", self._mailer.send(mail))

    async def _invited(self, email: str, inviter: Caller, organisation: str, token: str) -> None:
        # In the invited person's language if they have an account, else in the inviter's.
        user = await self._find(email)
        locale = user.locale if user else inviter.locale
        await self._mailer.send(
            emails.invitation(email, locale, inviter.name, organisation, self._web_url, token)
        )

    async def _signed_up(self, email: str, source: str, is_new: bool) -> None:
        # The first email of a new address counts towards the limits too.
        if not await may_email(self._sessions, email, source):
            return
        if is_new:
            await self._verification_wanted(email)
        elif user := await self._find(email):
            await self._mailer.send(emails.account_exists(user, self._web_url))

    async def _verification_wanted(self, email: str) -> None:
        user = await self._find(email)
        if user and user.email_verified_at is None:
            token = await self._new_link(user, "verify_email", VERIFY_LINK_LIFETIME)
            await self._mailer.send(emails.confirm_address(user, self._web_url, token))

    async def _reset_wanted(self, email: str) -> None:
        if user := await self._find(email):
            token = await self._new_link(user, "reset_password", RESET_LINK_LIFETIME)
            await self._mailer.send(emails.reset_password(user, self._web_url, token))

    async def _find(self, email: str) -> User | None:
        async with self._sessions() as db:
            return await db.scalar(select(User).where(User.email == email))

    async def _new_link(self, user: User, purpose: Purpose, lifetime: timedelta) -> str:
        """Makes a link token. Earlier links stay valid: anyone can ask for a new link, and that
        must not break the one its owner is about to open."""
        token, token_hash = new_token()
        async with self._sessions.begin() as db:
            db.add(
                EmailToken(
                    token_hash=token_hash,
                    user_id=user.id,
                    purpose=purpose,
                    expires_at=datetime.now(UTC) + lifetime,
                )
            )
        return token


def _account_mail(request: Request) -> AccountMail:
    mail: AccountMail = request.app.state.account_mail
    return mail


async def _count_try(request: Request, sessions: Database) -> None:
    await require(sessions, ACCOUNT_LIMIT, network(request))


AccountMails = Annotated[AccountMail, Depends(_account_mail)]
limited = [Depends(_count_try)]


class Asking(BaseModel):
    """Who sent the request."""

    user: Caller
    # Of the organisation whose single sign-on they came with.
    sso_organisation_id: UUID | None = None


class CurrentSession(Asking):
    token_hash: bytes
    user: Me


_bearer = HTTPBearer(
    scheme_name="KeyOrSignIn",
    auto_error=False,
    description="One of the organisation's API keys, or the token from signing in.",
)
_no_key = HTTPBearer(
    scheme_name="SignIn",
    auto_error=False,
    description="The token from signing in. API keys can't do this.",
)


async def _signed_in(
    sessions: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_no_key)],
) -> CurrentSession:
    if credentials:
        token_hash = hash_token(credentials.credentials)
        async with sessions() as db:
            found = (
                await db.execute(
                    select(User, Session.sso_organisation_id)
                    .join(Session)
                    .where(Session.token_hash == token_hash, Session.expires_at > func.now())
                )
            ).one_or_none()
        if found:
            user, sso = found
            return CurrentSession(token_hash=token_hash, user=Me.of(user), sso_organisation_id=sso)
    raise Problem(401, "unauthenticated", "Sign in first.")


RequireSignIn = Annotated[CurrentSession, Depends(_signed_in)]


async def _asking(
    sessions: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Asking:
    if credentials is None or not credentials.credentials.startswith(KEY_PREFIX):
        return await _signed_in(sessions, credentials)
    token_hash = hash_token(credentials.credentials)
    async with sessions.begin() as db:
        # The database shows a key to whoever has it.
        await db.execute(select(func.set_config("chargeweave.api_key", token_hash.hex(), True)))
        this = (ApiKey.token_hash == token_hash, ApiKey.expires_at > func.now())
        user = await db.scalar(select(User).join(ApiKey, ApiKey.user_id == User.id).where(*this))
        if user is None:
            raise Problem(401, "unauthenticated", "This API key is unknown, deleted or expired.")
        a_minute_ago = func.now() - timedelta(minutes=1)
        await db.execute(
            update(ApiKey)
            .where(*this, or_(ApiKey.last_used_at.is_(None), ApiKey.last_used_at < a_minute_ago))
            .values(last_used_at=func.now())
        )
        return Asking(user=Caller.model_validate(user, from_attributes=True))


# A person or an API key.
RequireCaller = Annotated[Asking, Depends(_asking)]

router = APIRouter(tags=["Accounts"])


@router.post(
    "/auth/sign-up",
    status_code=202,
    operation_id="signUp",
    summary="Create an account; the answer is the same if the address has one",
    responses=problems(422, 429),
    dependencies=limited,
)
async def sign_up(body: SignUp, request: Request, sessions: Database, mails: AccountMails) -> None:
    password_hash = await hash_password(body.password)
    async with sessions.begin() as db:
        new_id = await db.scalar(
            insert(User)
            .values(
                email=body.email, name=body.name, password_hash=password_hash, locale=body.locale
            )
            .on_conflict_do_nothing(index_elements=[User.email])
            .returning(User.id)
        )
    mails.signed_up(body.email, network(request), is_new=new_id is not None)


@router.post(
    "/auth/verify-email",
    status_code=204,
    operation_id="verifyEmail",
    summary="Confirm an email address with the link sent to it",
    responses=problems(400, 422, 429),
    dependencies=limited,
)
async def verify_email(body: TokenOnly, sessions: Database) -> None:
    async with sessions.begin() as db:
        user_id = await _use_link(db, body.token, "verify_email")
        await db.execute(
            update(User).where(User.id == user_id).values(email_verified_at=func.now())
        )


@router.post(
    "/auth/resend-verification",
    status_code=202,
    operation_id="resendVerification",
    summary="Send a new link to confirm an email address",
    responses=problems(422, 429),
    dependencies=limited,
)
async def resend_verification(
    body: EmailOnly, request: Request, sessions: Database, mails: AccountMails
) -> None:
    if not await may_email(sessions, body.email, network(request)):
        raise too_many_tries()
    mails.verification_wanted(body.email)


@router.post(
    "/auth/sign-in",
    operation_id="signIn",
    summary="Sign in and get a token",
    responses=problems(401, 403, 422, 429),
    dependencies=limited,
)
async def sign_in(body: SignIn, request: Request, sessions: Database) -> SignedIn:
    await require(sessions, SIGN_IN_LIMIT, f"{body.email}:{network(request)}")
    async with sessions() as db:
        user = await db.scalar(select(User).where(User.email == body.email))
    wrong = Problem(401, "invalid_credentials", "The email address or password is wrong.")
    if not await password_matches(user.password_hash if user else None, body.password) or not user:
        raise wrong
    if user.email_verified_at is None:
        raise Problem(403, "email_not_verified", "Confirm the email address first.")

    token, session = new_session(user.id, body.device_name)
    async with sessions.begin() as db:
        # The password may have been changed since it was checked. Changing it ends all sessions,
        # so this one must not slip in afterwards.
        unchanged = await db.scalar(
            select(User.id)
            .where(User.id == user.id, User.password_hash == user.password_hash)
            .with_for_update()
        )
        if unchanged is None:
            raise wrong
        db.add(session)
    return SignedIn(token=token, expires_at=session.expires_at, user=Me.of(user))


@router.post(
    "/auth/sign-out",
    status_code=204,
    operation_id="signOut",
    summary="End this session",
    responses=problems(401),
)
async def sign_out(current: RequireSignIn, sessions: Database) -> None:
    async with sessions.begin() as db:
        await db.execute(delete(Session).where(Session.token_hash == current.token_hash))


@router.post(
    "/auth/forgot-password",
    status_code=202,
    operation_id="forgotPassword",
    summary="Send a link to choose a new password, if the address has an account",
    responses=problems(422, 429),
    dependencies=limited,
)
async def forgot_password(
    body: EmailOnly, request: Request, sessions: Database, mails: AccountMails
) -> None:
    if not await may_email(sessions, body.email, network(request)):
        raise too_many_tries()
    mails.reset_wanted(body.email)


@router.post(
    "/auth/reset-password",
    status_code=204,
    operation_id="resetPassword",
    summary="Choose a new password with the link; every device is signed out",
    responses=problems(400, 422, 429),
    dependencies=limited,
)
async def reset_password(body: ResetPassword, sessions: Database) -> None:
    password_hash = await hash_password(body.password)
    async with sessions.begin() as db:
        user_id = await _use_link(db, body.token, "reset_password")
        # The link came by email, so the address is confirmed too.
        await db.execute(
            update(User)
            .where(User.id == user_id)
            .values(
                password_hash=password_hash,
                email_verified_at=func.coalesce(User.email_verified_at, func.now()),
            )
        )
        await db.execute(delete(Session).where(Session.user_id == user_id))


@router.get("/me", operation_id="getMe", summary="Who is signed in", responses=problems(401))
async def get_me(current: RequireSignIn) -> Me:
    return current.user


async def _use_link(db: AsyncSession, token: str, purpose: Purpose) -> UUID:
    """Uses up a link, and any others for the same purpose, and returns whose it was.

    If the transaction fails, they stay valid.
    """
    user_id: UUID | None = await db.scalar(
        delete(EmailToken)
        .where(
            EmailToken.token_hash == hash_token(token),
            EmailToken.purpose == purpose,
            EmailToken.expires_at > func.now(),
        )
        .returning(EmailToken.user_id)
    )
    if user_id is None:
        raise Problem(400, "invalid_token", "This link is unknown, used or expired.")
    await db.execute(
        delete(EmailToken).where(EmailToken.user_id == user_id, EmailToken.purpose == purpose)
    )
    return user_id
