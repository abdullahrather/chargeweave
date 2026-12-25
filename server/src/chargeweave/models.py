"""The database tables. Migrations create them; a test checks that both agree."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    ColumnElement,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    SQLColumnExpression,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, INT4MULTIRANGE, JSONB, Range
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from chargeweave.permissions import Permission


def sorted_as_read(name: SQLColumnExpression[str]) -> SQLColumnExpression[str]:
    """For ORDER BY: "Bay 2" comes before "Bay 10"."""
    return name.collate("natural_order")


class Base(DeclarativeBase):
    type_annotation_map = {  # noqa: RUF012  # SQLAlchemy's own way to set it
        str: Text,
        bytes: LargeBinary,
        datetime: DateTime(timezone=True),
    }


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("locale IN ('en', 'de')", name="users_locale_check"),
        CheckConstraint("email IS NOT NULL OR password_hash IS NULL", name="users_password_check"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    # Stored trimmed and in lower case, so one address can't sign up twice.
    # Null for an API key, which nobody can write to or sign in as.
    email: Mapped[str] = mapped_column(unique=True, nullable=True)
    name: Mapped[str]
    password_hash: Mapped[str | None]
    locale: Mapped[str]
    email_verified_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Session(Base):
    """A signed-in browser or app. Only a hash of its token is stored."""

    __tablename__ = "sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["sso_organisation_id", "user_id"],
            ["memberships.organisation_id", "memberships.user_id"],
            ondelete="CASCADE",
        ),
        Index("sessions_user_id_idx", "user_id"),
        Index("sessions_sso_organisation_id_user_id_idx", "sso_organisation_id", "user_id"),
    )

    token_hash: Mapped[bytes] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    device_name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    # When the person last said who they are, by signing in or again since then.
    confirmed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Whose single sign-on it came from. It ends when they are no member there any more.
    sso_organisation_id: Mapped[UUID | None]


class EmailToken(Base):
    """A link sent by email. It works once: using it deletes it. Only a hash is stored."""

    __tablename__ = "email_tokens"
    __table_args__ = (
        Index("email_tokens_user_id_idx", "user_id"),
        CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')", name="email_tokens_purpose_check"
        ),
    )

    token_hash: Mapped[bytes] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str]
    expires_at: Mapped[datetime]


class Passkey(Base):
    """A key that the person's phone or computer keeps. We only have the public half."""

    __tablename__ = "passkeys"
    __table_args__ = (Index("passkeys_user_id_idx", "user_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    # What the authenticator calls it.
    credential_id: Mapped[bytes] = mapped_column(unique=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    public_key: Mapped[bytes]
    # Some count how often they have signed. One that goes back was copied.
    sign_count: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_used_at: Mapped[datetime | None]


class PasskeyChallenge(Base):
    """What a browser was asked to sign. It works once: using it deletes it."""

    __tablename__ = "passkey_challenges"
    __table_args__ = (
        Index("passkey_challenges_user_id_idx", "user_id"),
        CheckConstraint(
            "purpose IN ('add', 'sign_in', 'confirm')", name="passkey_challenges_purpose_check"
        ),
        CheckConstraint(
            "(purpose = 'sign_in') = (user_id IS NULL)", name="passkey_challenges_check"
        ),
    )

    challenge_hash: Mapped[bytes] = mapped_column(primary_key=True)
    purpose: Mapped[str]
    # Nobody knows yet who it is when they sign in.
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime]


class RateLimit(Base):
    """How often something was tried in the current time window."""

    __tablename__ = "rate_limits"
    # Fast to write; a database crash only resets the counts.
    __table_args__ = ({"prefixes": ["UNLOGGED"]},)

    # A hash, so no email or network addresses pile up here.
    key_hash: Mapped[bytes] = mapped_column(primary_key=True)
    tries: Mapped[int]
    window_ends_at: Mapped[datetime]


# The tables from here on belong to an organisation. Row-level security in the database shows the
# server only the rows of the organisation that tenancy.py entered.

ROLES = "role IN ('owner', 'operator', 'technician', 'viewer', 'own')"
OWN_ROLE = "(role = 'own') = (own_role_id IS NOT NULL)"


def _of_own_role() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organisation_id", "own_role_id"], ["own_roles.organisation_id", "own_roles.id"]
    )


class Organisation(Base):
    __tablename__ = "organisations"
    __table_args__ = (
        CheckConstraint(
            "(roaming_country IS NULL) = (roaming_party IS NULL)"
            " AND roaming_country ~ '^[A-Z]{2}$' AND roaming_party ~ '^[A-Z0-9]{3}$'",
            name="organisations_roaming_check",
        ),
        UniqueConstraint("roaming_country", "roaming_party", name="organisations_roaming_key"),
        CheckConstraint(
            "emptied_at IS NULL OR deleted_at IS NOT NULL", name="organisations_emptied_check"
        ),
        CheckConstraint("colour ~ '^#[0-9a-f]{6}$'", name="organisations_colour_check"),
        CheckConstraint(
            "forget_drivers_after BETWEEN 1 AND 120",
            name="organisations_forget_drivers_after_check",
        ),
        ForeignKeyConstraint(
            ["id", "logo_id"],
            ["logos.organisation_id", "logos.id"],
            name="organisations_logo_fkey",
            use_alter=True,
        ),
    )

    # Made by the server, which has to enter the organisation before it can save it.
    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str]
    accept_unknown_cards: Mapped[bool] = mapped_column(server_default=text("false"))
    # When something becomes an alarm, and when an alarm nobody takes is emailed. Null for never.
    alarm_offline_minutes: Mapped[int | None] = mapped_column(server_default=text("10"))
    alarm_fault_minutes: Mapped[int | None] = mapped_column(server_default=text("2"))
    alarm_unused_days: Mapped[int | None]
    # So long before a vehicle leaves without enough.
    alarm_at_risk_minutes: Mapped[int | None] = mapped_column(server_default=text("120"))
    alarm_email_minutes: Mapped[int | None] = mapped_column(server_default=text("15"))
    # Goes up with every change to the cards.
    cards_version: Mapped[int] = mapped_column(server_default=text("0"))
    # Who it is to roaming partners, such as DE and NLD. Both or none.
    roaming_country: Mapped[str | None]
    roaming_party: Mapped[str | None]
    # Whether members have to come with its single sign-on. Owners never have to.
    sso_required: Mapped[bool] = mapped_column(server_default=text("false"))
    # What guests see, such as #0a7d4b.
    colour: Mapped[str | None]
    logo_id: Mapped[UUID | None]
    # After so many months, sessions no longer say which card or vehicle it was. Null for never.
    forget_drivers_after: Mapped[int | None] = mapped_column(
        SmallInteger, server_default=text("24")
    )
    # Whether questions about the network may go to the server's AI model.
    assistant: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Since then nobody is in it, and since the second only its books are there.
    deleted_at: Mapped[datetime | None]
    emptied_at: Mapped[datetime | None]


class Logo(Base):
    """A logo as PNG. Those that were replaced stay as long as an invoice shows them."""

    __tablename__ = "logos"

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, unique=True)
    width: Mapped[int]
    height: Mapped[int]
    # Whether it needs something dark behind it.
    on_dark: Mapped[bool]
    image: Mapped[bytes]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class OwnRole(Base):
    """A role that the organisation made itself."""

    __tablename__ = "own_roles"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        Index("own_roles_name_idx", "organisation_id", func.lower(text("name")), unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    permissions: Mapped[list[Permission]] = mapped_column(ARRAY(Text))


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        CheckConstraint(ROLES, name="memberships_role_check"),
        CheckConstraint(OWN_ROLE, name="memberships_own_role_check"),
        _of_own_role(),
        Index("memberships_organisation_id_own_role_id_idx", "organisation_id", "own_role_id"),
        Index("memberships_user_id_idx", "user_id"),
    )

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str]
    own_role_id: Mapped[UUID | None]
    # Whether they want emails about alarms. Viewers get none.
    alarm_emails: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Conversation(Base):
    """What somebody asked the assistant. Only that person sees it."""

    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        ForeignKeyConstraint(
            ["organisation_id", "user_id"],
            ["memberships.organisation_id", "memberships.user_id"],
            ondelete="CASCADE",
        ),
        Index(
            "conversations_organisation_id_user_id_changed_at_idx",
            "organisation_id",
            "user_id",
            "changed_at",
        ),
        Index("conversations_changed_at_idx", "changed_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    user_id: Mapped[UUID]
    title: Mapped[str]
    # Which model, instructions and lookups it began with.
    setup: Mapped[str]
    # For the model. Not JSONB, which would sort it: it has to go back as it came.
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "conversation_id"],
            ["conversations.organisation_id", "conversations.id"],
            ondelete="CASCADE",
        ),
        Index(
            "questions_organisation_id_conversation_id_id_idx",
            "organisation_id",
            "conversation_id",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    conversation_id: Mapped[UUID]
    question: Mapped[str]
    answer: Mapped[str]
    lookups: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    model: Mapped[str]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    asked_at: Mapped[datetime]


class Investigation(Base):
    """What the AI found out about an alarm or a ticket."""

    __tablename__ = "investigations"
    __table_args__ = (
        CheckConstraint("num_nonnulls(alarm_id, ticket_id) = 1", name="investigations_check"),
        ForeignKeyConstraint(
            ["organisation_id", "alarm_id"],
            ["alarms.organisation_id", "alarms.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "ticket_id"],
            ["tickets.organisation_id", "tickets.id"],
            ondelete="CASCADE",
        ),
        Index("investigations_organisation_id_alarm_id_idx", "organisation_id", "alarm_id"),
        Index("investigations_organisation_id_ticket_id_idx", "organisation_id", "ticket_id"),
        Index("investigations_made_by_idx", "made_by"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    alarm_id: Mapped[UUID | None]
    ticket_id: Mapped[UUID | None]
    report: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Those the report rests on. Kept here, because stations' messages are deleted earlier.
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    lookups: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    model: Mapped[str]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    made_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    made_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ApiKey(Base):
    """For a program. It acts as a user of its own. Only a hash of the key is stored."""

    __tablename__ = "api_keys"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "user_id"],
            ["memberships.organisation_id", "memberships.user_id"],
            ondelete="CASCADE",
        ),
        Index("api_keys_organisation_id_user_id_idx", "organisation_id", "user_id"),
        Index("api_keys_created_by_idx", "created_by"),
    )

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    # How it begins, to tell it from others.
    begins: Mapped[str]
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    last_used_at: Mapped[datetime | None]


class OrganisationDomain(Base):
    """What comes after the @ in its people's addresses."""

    __tablename__ = "organisation_domains"
    __table_args__ = (
        UniqueConstraint("organisation_id", "domain"),
        Index(
            "organisation_domains_proven_idx",
            "domain",
            unique=True,
            postgresql_where=text("proven_at IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    domain: Mapped[str]
    # What the DNS has to say.
    proof: Mapped[str]
    # When it did.
    proven_at: Mapped[datetime | None]


class IdentityProvider(Base):
    """Where an organisation keeps its people's accounts."""

    __tablename__ = "identity_providers"
    __table_args__ = (
        CheckConstraint(
            "role IN ('operator', 'technician', 'viewer', 'own')",
            name="identity_providers_role_check",
        ),
        CheckConstraint(
            "(role IS NOT DISTINCT FROM 'own') = (own_role_id IS NOT NULL)",
            name="identity_providers_own_role_check",
        ),
        CheckConstraint(
            "CASE kind"
            " WHEN 'oidc' THEN client_id IS NOT NULL AND client_secret IS NOT NULL"
            " AND metadata_url IS NULL AND metadata_text IS NULL"
            " WHEN 'saml' THEN client_id IS NULL AND client_secret IS NULL"
            " AND num_nonnulls(metadata_url, metadata_text) = 1"
            " ELSE false END",
            name="identity_providers_kind_check",
        ),
        _of_own_role(),
        Index(
            "identity_providers_organisation_id_own_role_id_idx", "organisation_id", "own_role_id"
        ),
    )

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str]
    # What it calls itself.
    issuer: Mapped[str]
    # With OpenID Connect. The secret is encrypted.
    client_id: Mapped[str | None]
    client_secret: Mapped[bytes | None]
    # With SAML: where its metadata is, or the metadata itself.
    metadata_url: Mapped[str | None]
    metadata_text: Mapped[str | None]
    # Of people who come for the first time without an invitation. Null if they can't.
    role: Mapped[str | None]
    own_role_id: Mapped[UUID | None]
    # When somebody signed in with it first.
    worked_at: Mapped[datetime | None]


class SsoIdentity(Base):
    """Which member somebody at the identity provider is."""

    __tablename__ = "identities"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "user_id"],
            ["memberships.organisation_id", "memberships.user_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("organisation_id", "user_id"),
    )

    organisation_id: Mapped[UUID] = mapped_column(primary_key=True)
    # What the provider calls them, which never changes, unlike an address.
    subject: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[UUID]


class SsoSignIn(Base):
    """Somebody who went to the identity provider and isn't back yet."""

    __tablename__ = "sso_sign_ins"
    __table_args__ = (
        CheckConstraint("locale IN ('en', 'de')", name="sso_sign_ins_locale_check"),
        CheckConstraint("(code_hash IS NULL) = (claims IS NULL)", name="sso_sign_ins_claims_check"),
        Index("sso_sign_ins_organisation_id_idx", "organisation_id"),
    )

    state_hash: Mapped[bytes] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    # Only the browser that went there can come back.
    browser_hash: Mapped[bytes]
    # What the provider has to repeat. With SAML, the ID of our request.
    nonce: Mapped[str]
    # Only with OpenID Connect.
    verifier: Mapped[str | None]
    # Only with SAML, whose answer comes before the browser does: what it said about the person,
    # and what the browser gets to show for it.
    code_hash: Mapped[bytes | None]
    claims: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    locale: Mapped[str]
    expires_at: Mapped[datetime]


class ScimToken(Base):
    """With it, the identity provider says who the members are. Only its hash is stored."""

    __tablename__ = "scim_tokens"
    __table_args__ = (Index("scim_tokens_created_by_idx", "created_by"),)

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    # How it begins, to tell it from others.
    begins: Mapped[str]
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_used_at: Mapped[datetime | None]


class ScimUser(Base):
    """Somebody whom the identity provider told us about, also while they are switched off."""

    __tablename__ = "scim_users"
    __table_args__ = (
        UniqueConstraint("organisation_id", "user_id"),
        Index("scim_users_user_name_idx", "organisation_id", text("lower(user_name)"), unique=True),
        Index("scim_users_organisation_id_external_id_idx", "organisation_id", "external_id"),
        Index("scim_users_user_id_idx", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("scim_tokens.organisation_id", ondelete="CASCADE")
    )
    # Unknown until they are switched on for the first time.
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user_name: Mapped[str]
    external_id: Mapped[str | None]
    # What the provider said, as far as we keep it.
    resource: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Webhook(Base):
    """An address of the organisation's own programs, which is told what happens."""

    __tablename__ = "webhooks"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        CheckConstraint("paused IN ('person', 'gone', 'failing')", name="webhooks_paused_check"),
        Index("webhooks_created_by_idx", "created_by"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    url: Mapped[str]
    # What its messages are signed with, encrypted.
    secret: Mapped[bytes]
    # The types it wants to hear of.
    events: Mapped[list[str]] = mapped_column(ARRAY(Text))
    # Why it isn't told anything, if so: a person paused it, or the server gave it up.
    paused: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Since it last took something. It is left alone for a moment after each failure.
    failures: Mapped[int] = mapped_column(server_default=text("0"))
    failing_since: Mapped[datetime | None]
    rests_until: Mapped[datetime | None]


class WebhookDelivery(Base):
    """One event for one webhook. Triggers write it together with what happened."""

    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "webhook_id"],
            ["webhooks.organisation_id", "webhooks.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "state IN ('waiting', 'delivered', 'failed')", name="webhook_deliveries_state_check"
        ),
        Index(
            "webhook_deliveries_organisation_id_webhook_id_id_idx",
            "organisation_id",
            "webhook_id",
            "id",
        ),
        Index(
            "webhook_deliveries_waiting_idx",
            "webhook_id",
            "next_at",
            postgresql_where=text("state = 'waiting'"),
        ),
        Index("webhook_deliveries_created_at_idx", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    webhook_id: Mapped[UUID]
    type: Mapped[str]
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    state: Mapped[str] = mapped_column(server_default=text("'waiting'"))
    tries: Mapped[int] = mapped_column(server_default=text("0"))
    next_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Of the last try: when it was, and what the other server answered, or why there is no answer.
    tried_at: Mapped[datetime | None]
    status: Mapped[int | None]
    problem: Mapped[str | None]


class Invitation(Base):
    """An emailed link to join an organisation. Only a hash of its token is stored."""

    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint(ROLES, name="invitations_role_check"),
        CheckConstraint(OWN_ROLE, name="invitations_own_role_check"),
        _of_own_role(),
        Index("invitations_organisation_id_own_role_id_idx", "organisation_id", "own_role_id"),
        UniqueConstraint("organisation_id", "email"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    email: Mapped[str]
    role: Mapped[str]
    own_role_id: Mapped[UUID | None]
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    expires_at: Mapped[datetime]


class AuditEntry(Base):
    """Who did what. The server can add entries but not change or delete them."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("audit_log_organisation_id_id_idx", "organisation_id", "id"),
        Index("audit_log_actor_id_idx", "actor_id"),
        Index("audit_log_created_at_idx", "created_at"),
        Index("audit_log_email_idx", text("(details ->> 'email')")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str]
    details: Mapped[dict[str, str]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Vehicle(Base):
    """A van, bus or car of the organisation's own fleet."""

    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "name"),
        UniqueConstraint("organisation_id", "plate"),
        ForeignKeyConstraint(
            ["organisation_id", "site_id"],
            ["sites.organisation_id", "sites.id"],
            ondelete="SET NULL (site_id)",
        ),
        CheckConstraint("battery_kwh > 0", name="vehicles_battery_kwh_check"),
        CheckConstraint(
            "keeps_percent IS NULL"
            " OR (keeps_percent BETWEEN 10 AND 90 AND battery_kwh IS NOT NULL)",
            name="vehicles_keeps_percent_check",
        ),
        Index("vehicles_organisation_id_site_id_idx", "organisation_id", "site_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    plate: Mapped[str | None]
    battery_kwh: Mapped[int | None]
    # Where it usually charges.
    site_id: Mapped[UUID | None]
    # It may give something back as long as so much is left in its battery. Null: it never does.
    keeps_percent: Mapped[int | None]
    # As timetables.py describes it.
    timetable: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def _of_vehicle() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organisation_id", "vehicle_id"],
        ["vehicles.organisation_id", "vehicles.id"],
        ondelete="SET NULL (vehicle_id)",
    )


class Card(Base):
    """A card that may charge."""

    __tablename__ = "cards"
    __table_args__ = (
        UniqueConstraint("organisation_id", "number"),
        UniqueConstraint("organisation_id", "id"),
        _of_vehicle(),
        CheckConstraint(
            "(contract_serial IS NULL) = (contract_ends_at IS NULL)"
            " AND (contract_serial IS NULL OR NOT at_partners)",
            name="cards_contract_check",
        ),
        Index(
            "cards_organisation_id_vehicle_id_idx",
            "organisation_id",
            "vehicle_id",
            postgresql_where=text("vehicle_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    # In upper case.
    number: Mapped[str]
    label: Mapped[str]
    blocked: Mapped[bool] = mapped_column(server_default=text("false"))
    # Roaming partners are told its number, and it may charge at their stations.
    at_partners: Mapped[bool] = mapped_column(server_default=text("false"))
    vehicle_id: Mapped[UUID | None]
    expires_at: Mapped[datetime | None]
    # Of the certificate, if a car holds it for Plug and Charge. The number is its eMAID then.
    contract_serial: Mapped[str | None]
    contract_ends_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PriceList(Base):
    """What charging costs drivers."""

    __tablename__ = "price_lists"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        Index(
            "price_lists_name_idx",
            "organisation_id",
            "name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "price_lists_usual_idx",
            "organisation_id",
            unique=True,
            postgresql_where=text("usual"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    # It counts wherever no other one is chosen.
    usual: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Sessions still point at its versions.
    deleted_at: Mapped[datetime | None]


def _of_price_list(ondelete: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organisation_id", "price_list_id"],
        ["price_lists.organisation_id", "price_lists.id"],
        ondelete=ondelete,
    )


class PriceListVersion(Base):
    """Its prices from a moment on, until the next version. The server can't change them."""

    __tablename__ = "price_list_versions"
    __table_args__ = (
        _of_price_list("CASCADE"),
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "price_list_id", "valid_from"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    price_list_id: Mapped[UUID]
    valid_from: Mapped[datetime]
    # As in pricing.Prices.
    prices: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def _of_version() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organisation_id", "price_version_id"],
        ["price_list_versions.organisation_id", "price_list_versions.id"],
        # An organisation is deleted with both of them, in any order.
        deferrable=True,
        initially="DEFERRED",
    )


class Site(Base):
    """A place with charging stations, such as a car park."""

    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        CheckConstraint("(stay_hours IS NULL) = (stay_kwh IS NULL)", name="sites_stay_check"),
        CheckConstraint("guest_reserve BETWEEN 20 AND 5000", name="sites_guest_reserve_check"),
        _of_price_list("SET NULL (price_list_id)"),
        Index("sites_organisation_id_price_list_id_idx", "organisation_id", "price_list_id"),
        Index(
            "sites_for_guests_idx",
            "latitude",
            "longitude",
            postgresql_where=text("guest_reserve IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    address: Mapped[str]
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    # How long cars usually stay at least, and what they need then. Without it nobody waits.
    stay_hours: Mapped[int | None]
    stay_kwh: Mapped[int | None]
    # In cents for a kWh: what the site pays besides the exchange price, and what it gets for its
    # own solar power.
    on_top: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="0")
    fed_in: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default="0")
    # What drivers pay here, unless it is the usual list.
    price_list_id: Mapped[UUID | None]
    # What guests have to reserve on their card, in whole euros or whatever the prices are in.
    # Without it only cards that are known can charge here.
    guest_reserve: Mapped[int | None]
    # As in roaming.shown.RoamingAddress. Without it partners don't see the site.
    roaming_address: Mapped[dict[str, str] | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Circuit(Base):
    """A circuit of a site. Its fuse trips when one of its phases carries too much."""

    __tablename__ = "circuits"
    __table_args__ = (
        UniqueConstraint("organisation_id", "site_id", "id"),
        ForeignKeyConstraint(
            ["organisation_id", "site_id"],
            ["sites.organisation_id", "sites.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "site_id", "parent_id"],
            ["circuits.organisation_id", "circuits.site_id", "circuits.id"],
        ),
        Index(
            "circuits_organisation_id_site_id_parent_id_idx",
            "organisation_id",
            "site_id",
            "parent_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    site_id: Mapped[UUID]
    # The circuit that feeds it. The server may not change it, so no circuit is below itself.
    parent_id: Mapped[UUID | None]
    name: Mapped[str]
    amps: Mapped[int]
    # The most that everything but charging stations takes from each phase.
    building_amps: Mapped[int | None]
    meter_key_hash: Mapped[bytes | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class BuildingReading(Base):
    """What everything but charging stations took from a circuit's L1, L2 and L3. Kept for a day."""

    __tablename__ = "building_readings"
    __table_args__ = (Index("building_readings_organisation_id_idx", "organisation_id"),)

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    circuit_id: Mapped[UUID] = mapped_column(
        ForeignKey("circuits.id", ondelete="CASCADE"), primary_key=True
    )
    at: Mapped[datetime] = mapped_column(primary_key=True, server_default=func.now())
    amps: Mapped[list[Decimal]] = mapped_column(ARRAY(Numeric(7, 1)))


class BuildingQuarter(Base):
    """The readings of a quarter of an hour, added up over all phases. Kept for ten days."""

    __tablename__ = "building_quarters"
    __table_args__ = (Index("building_quarters_organisation_id_idx", "organisation_id"),)

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    circuit_id: Mapped[UUID] = mapped_column(
        ForeignKey("circuits.id", ondelete="CASCADE"), primary_key=True
    )
    starts_at: Mapped[datetime] = mapped_column(primary_key=True)
    amps: Mapped[Decimal] = mapped_column(Numeric(12, 1))
    readings: Mapped[int]


class Battery(Base):
    """One that stays at a site. Watts are below zero when it gives power."""

    __tablename__ = "batteries"
    __table_args__ = (Index("batteries_organisation_id_idx", "organisation_id"),)

    circuit_id: Mapped[UUID] = mapped_column(
        ForeignKey("circuits.id", ondelete="CASCADE"), primary_key=True
    )
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    kwh: Mapped[int]
    kw: Mapped[int]
    key_hash: Mapped[bytes | None]
    # What it last said about itself.
    percent: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    watts: Mapped[int | None]
    reported_at: Mapped[datetime | None]
    # What the planner wants it to do.
    planned_watts: Mapped[int] = mapped_column(server_default="0")
    planned_until: Mapped[datetime | None]
    # What load management lets it do, for the next time it asks.
    next_watts: Mapped[int] = mapped_column(server_default="0")
    next_until: Mapped[datetime | None]
    # What it was told the last time.
    told_watts: Mapped[int] = mapped_column(server_default="0")
    told_until: Mapped[datetime | None]
    # More than that, from before. If it didn't hear the last answer, it still counts.
    before_watts: Mapped[int] = mapped_column(server_default="0")
    before_until: Mapped[datetime | None]


class Gateway(Base):
    """A running gateway. It belongs to no organisation."""

    __tablename__ = "gateways"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    seen_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Backup(Base):
    """A copy of the whole database that was made and checked. The server only reads it."""

    __tablename__ = "backups"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    finished_at: Mapped[datetime] = mapped_column(server_default=func.now())
    bytes: Mapped[int] = mapped_column(BigInteger)


class ExchangePrice(Base):
    """What electricity costs for a quarter of an hour, the same for every organisation."""

    __tablename__ = "exchange_prices"

    starts_at: Mapped[datetime] = mapped_column(primary_key=True)
    euros_per_mwh: Mapped[Decimal] = mapped_column(Numeric(8, 2))


class Station(Base):
    """A charging station. It signs in with its identity and a password we only keep a hash of."""

    __tablename__ = "stations"
    __table_args__ = (
        UniqueConstraint("organisation_id", "identity"),
        UniqueConstraint("guest_code"),
        UniqueConstraint("organisation_id", "id"),
        ForeignKeyConstraint(["organisation_id", "site_id"], ["sites.organisation_id", "sites.id"]),
        ForeignKeyConstraint(
            ["organisation_id", "site_id", "circuit_id"],
            ["circuits.organisation_id", "circuits.site_id", "circuits.id"],
        ),
        CheckConstraint("(plan_column IS NULL) = (plan_row IS NULL)", name="stations_plan_check"),
        CheckConstraint("kilowatts BETWEEN 1 AND 1000", name="stations_kilowatts_check"),
        CheckConstraint("plug IN ('type_2', 'ccs', 'chademo')", name="stations_plug_check"),
        CheckConstraint("(kilowatts IS NULL) = (plug IS NULL)", name="stations_outlet_check"),
        _of_price_list("SET NULL (price_list_id)"),
        Index("stations_organisation_id_price_list_id_idx", "organisation_id", "price_list_id"),
        Index("stations_organisation_id_site_id_idx", "organisation_id", "site_id"),
        Index(
            "stations_plan_idx",
            "organisation_id",
            "site_id",
            "plan_column",
            "plan_row",
            unique=True,
            postgresql_where=text("plan_column IS NOT NULL"),
        ),
        Index(
            "stations_circuit_id_idx",
            "organisation_id",
            "site_id",
            "circuit_id",
            postgresql_where=text("circuit_id IS NOT NULL"),
        ),
        Index(
            "stations_gateway_id_idx",
            "gateway_id",
            postgresql_where=text("gateway_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    site_id: Mapped[UUID]
    name: Mapped[str]
    identity: Mapped[str]
    password_hash: Mapped[bytes]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # What the QR codes at its charging points say.
    guest_code: Mapped[str] = mapped_column(
        server_default=text(
            "substr(replace((gen_random_uuid())::text, '-'::text, ''::text), 1, 10)"
        )
    )
    # All three or none: the circuit it hangs on, the most amps per phase of each charging point,
    # and the circuit's phases that its own are on.
    circuit_id: Mapped[UUID | None]
    amps: Mapped[int | None]
    phases: Mapped[str | None]
    # The most that each of its charging points gives, and what they have for the car. Both or none.
    kilowatts: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    plug: Mapped[str | None]
    # Its square on the plan of the site, counted from zero. Both or none.
    plan_column: Mapped[int | None]
    plan_row: Mapped[int | None]
    # What drivers pay here, unless it is what its site has.
    price_list_id: Mapped[UUID | None]
    # The connection that speaks for the station now. Clearing it ends that connection.
    connection_id: Mapped[UUID | None]
    # The gateway that has it.
    gateway_id: Mapped[UUID | None]
    last_seen_at: Mapped[datetime | None]
    # The version of the organisation's cards that the station keeps itself.
    cards_version: Mapped[int] = mapped_column(server_default=text("0"))
    # The last number given to a list of cards, or a part of one, for this station.
    card_list_number: Mapped[int] = mapped_column(server_default=text("0"))
    # From here on, what the station says about itself.
    ocpp_version: Mapped[str | None]
    vendor: Mapped[str | None]
    model: Mapped[str | None]
    serial_number: Mapped[str | None]
    firmware_version: Mapped[str | None]
    status: Mapped[str | None]
    status_since: Mapped[datetime | None]
    error: Mapped[str | None]


def _of_station() -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organisation_id", "station_id"],
        ["stations.organisation_id", "stations.id"],
        ondelete="CASCADE",
    )


class Connector(Base):
    """A cable or socket of a station, as the station last reported it."""

    __tablename__ = "connectors"
    __table_args__ = (
        _of_station(),
        Index("connectors_organisation_id_station_id_idx", "organisation_id", "station_id"),
    )

    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID] = mapped_column(primary_key=True)
    # A charging point that serves one car at a time, and may have several connectors.
    evse: Mapped[int] = mapped_column(primary_key=True)
    connector: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str]
    error: Mapped[str | None]
    # When the status last changed.
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # From here on its uptime is measured.
    known_since: Mapped[datetime] = mapped_column(server_default=func.now())


class Downtime(Base):
    """When a station or a connector was out of use. Only the database's triggers write here."""

    __tablename__ = "downtimes"
    __table_args__ = (
        _of_station(),
        CheckConstraint(
            "state IN ('faulted', 'unavailable') OR (state = 'offline' AND evse = 0)",
            name="downtimes_state_check",
        ),
        CheckConstraint("ended_at >= began_at", name="downtimes_ended_check"),
        Index(
            "downtimes_open_idx",
            "station_id",
            "evse",
            "connector",
            text("(state = 'offline')"),
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        Index(
            "downtimes_organisation_id_station_id_began_at_idx",
            "organisation_id",
            "station_id",
            "began_at",
        ),
        Index("downtimes_organisation_id_ended_at_idx", "organisation_id", "ended_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID]
    # Both 0 if it was the whole station.
    evse: Mapped[int]
    connector: Mapped[int]
    state: Mapped[str]
    error: Mapped[str | None]
    began_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]


class Maintenance(Base):
    """When a site or a station is worked on, planned ahead."""

    __tablename__ = "maintenance"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "site_id"],
            ["sites.organisation_id", "sites.id"],
            ondelete="CASCADE",
        ),
        _of_station(),
        CheckConstraint("ends_at > begins_at", name="maintenance_ends_check"),
        Index("maintenance_organisation_id_site_id_idx", "organisation_id", "site_id"),
        Index("maintenance_organisation_id_station_id_idx", "organisation_id", "station_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    site_id: Mapped[UUID]
    # Null: all of the site.
    station_id: Mapped[UUID | None]
    begins_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    reason: Mapped[str]


class ChargingLimit(Base):
    """What a charging point may take from each phase: now, or once that has run out."""

    __tablename__ = "charging_limits"
    __table_args__ = (
        _of_station(),
        Index("charging_limits_organisation_id_idx", "organisation_id"),
    )

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    station_id: Mapped[UUID] = mapped_column(primary_key=True)
    evse: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(primary_key=True)
    # What the station has agreed to.
    amps: Mapped[int | None]
    until: Mapped[datetime | None]
    # What it is asked for and hasn't answered yet. No amps: to forget the limit.
    asked_at: Mapped[datetime | None]
    asked_amps: Mapped[int | None]
    asked_until: Mapped[datetime | None]
    # The most it was asked for before that without an answer. It may have heard it.
    doubt_amps: Mapped[int | None]
    doubt_until: Mapped[datetime | None]
    # Why it didn't agree to the last limit it answered.
    refusal: Mapped[str | None]
    answered_at: Mapped[datetime | None]
    # When it was last allowed to charge after it wasn't, or the other way round.
    turned_at: Mapped[datetime | None]


class StationMessage(Base):
    """A message to or from a station, exactly as it was sent. Kept for 30 days."""

    __tablename__ = "station_messages"
    __table_args__ = (
        _of_station(),
        Index(
            "station_messages_organisation_id_station_id_id_idx",
            "organisation_id",
            "station_id",
            "id",
        ),
        Index("station_messages_created_at_idx", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID]
    from_station: Mapped[bool]
    content: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ChargingSession(Base):
    """One car charging at one connector, from start to end."""

    __tablename__ = "charging_sessions"
    __table_args__ = (
        _of_station(),
        _of_vehicle(),
        _of_version(),
        UniqueConstraint("station_id", "transaction_id"),
        UniqueConstraint("organisation_id", "id"),
        CheckConstraint(
            "(leaves_at IS NULL) = (wanted_kwh IS NULL)", name="charging_sessions_wish_check"
        ),
        Index(
            "charging_sessions_not_ended_idx",
            "station_id",
            "evse",
            postgresql_where=text("ended_at IS NULL"),
        ),
        Index(
            "charging_sessions_organisation_id_station_id_id_idx",
            "organisation_id",
            "station_id",
            "id",
        ),
        Index(
            "charging_sessions_of_vehicles_idx",
            "organisation_id",
            "vehicle_id",
            postgresql_where=text("ended_at IS NULL AND vehicle_id IS NOT NULL"),
        ),
        Index(
            "charging_sessions_organisation_id_vehicle_id_id_idx",
            "organisation_id",
            "vehicle_id",
            "id",
            postgresql_where=text("vehicle_id IS NOT NULL"),
        ),
        Index(
            "charging_sessions_price_version_id_idx",
            "organisation_id",
            "price_version_id",
            postgresql_where=text("price_version_id IS NOT NULL"),
        ),
        Index("charging_sessions_organisation_id_started_at_idx", "organisation_id", "started_at"),
        Index(
            "charging_sessions_with_driver_idx",
            "organisation_id",
            "started_at",
            postgresql_where=text("card_number IS NOT NULL OR vehicle_id IS NOT NULL"),
        ),
        Index(
            "charging_sessions_going_on_idx",
            "id",
            postgresql_where=text("ended_at IS NULL AND NOT abandoned"),
        ),
        Index("charging_sessions_cost_due_idx", "id", postgresql_where=text("cost_due")),
        ForeignKeyConstraint(
            ["organisation_id", "partner_permission_id"],
            ["partner_permissions.organisation_id", "partner_permissions.id"],
            ondelete="SET NULL (partner_permission_id)",
        ),
        Index(
            "charging_sessions_partner_permission_idx",
            "organisation_id",
            "partner_permission_id",
            postgresql_where=text("partner_permission_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID]
    # What the station calls it.
    transaction_id: Mapped[str]
    # In OCPP 1.6 the server makes the id: the station's next number.
    number: Mapped[int | None]
    # What it was started with: a card, or the number a command to start was given.
    card_number: Mapped[str | None]
    # The one the card belonged to then. A trigger sets it together with the card.
    vehicle_id: Mapped[UUID | None]
    # If the driver is a partner's.
    partner_permission_id: Mapped[UUID | None]
    # OCPP 2.0.1 may start before the car is plugged in.
    evse: Mapped[int | None]
    connector: Mapped[int | None]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    stop_reason: Mapped[str | None]
    # The station's energy meter counts on and on; the difference is what the car got.
    meter_start_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    meter_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    power_w: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    # What the car gave back, by a meter of its own. Nothing else here is less because of it.
    returned_meter_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    returned_wh: Mapped[Decimal] = mapped_column(Numeric(14, 3), server_default="0")
    returned_w: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    # The most power that the car could give back there, if it can and the station said so.
    can_return_w: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    soc: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    # What it takes from each of the station's phases.
    amps: Mapped[list[Decimal] | None] = mapped_column(ARRAY(Numeric(7, 1)))
    measured_at: Mapped[datetime | None]
    # Whether the station has told us of the start, or only of what came after it.
    start_reported: Mapped[bool] = mapped_column(server_default=text("false"))
    # What the station itself calls the meter at the start and at the end.
    begin_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    end_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    # The numbers of the reports that arrived, which OCPP 2.0.1 counts for each session.
    received: Mapped[list[Range[int]]] = mapped_column(INT4MULTIRANGE, server_default="{}")
    # The next car charges there already, and the station never said that this one was done.
    abandoned: Mapped[bool] = mapped_column(server_default=text("false"))
    # When this driver leaves, and what the car should have got by then. Else as usual at the site.
    leaves_at: Mapped[datetime | None]
    wanted_kwh: Mapped[int | None]
    # The prices that counted there when it began. A trigger sets it.
    price_version_id: Mapped[UUID | None]
    # It is over, and something was reported since its cost was worked out.
    cost_due: Mapped[bool] = mapped_column(server_default=text("false"))

    @hybrid_property
    def kept_wh(self) -> Decimal | None:
        """What the car got and still has."""
        if self.meter_wh is None or self.meter_start_wh is None:
            return None
        return self.meter_wh - self.meter_start_wh - self.returned_wh

    @kept_wh.inplace.expression
    @classmethod
    def _kept_wh(cls) -> ColumnElement[Decimal | None]:
        return cls.meter_wh - cls.meter_start_wh - cls.returned_wh


class SessionCost(Base):
    """What a session cost, as far as was known then. The newest counts, and none is changed."""

    __tablename__ = "session_costs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "session_id"],
            ["charging_sessions.organisation_id", "charging_sessions.id"],
            ondelete="CASCADE",
        ),
        _of_version(),
        CheckConstraint("total >= 0", name="session_costs_total_check"),
        CheckConstraint("tax BETWEEN 0 AND total", name="session_costs_check"),
        Index(
            "session_costs_organisation_id_session_id_id_idx", "organisation_id", "session_id", "id"
        ),
        Index(
            "session_costs_organisation_id_price_version_id_idx",
            "organisation_id",
            "price_version_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    session_id: Mapped[UUID]
    worked_out_at: Mapped[datetime] = mapped_column(server_default=func.now())
    price_version_id: Mapped[UUID]
    currency: Mapped[str]
    # In hundredths of the currency. The total contains the tax.
    total: Mapped[int] = mapped_column(BigInteger)
    tax: Mapped[int] = mapped_column(BigInteger)
    # As in price_lists.CostLine.
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # What the session charged, also without a price for it.
    kwh: Mapped[Decimal | None] = mapped_column(Numeric)


class LedgerTransaction(Base):
    """A booking of what a session costs, or the opposite of one that turned out wrong. Or a
    booking of money that was taken or given back, or of what the owner of a site gets.

    It names the session and the places without pointing at them, because it stays when they are
    deleted. The database refuses changes, and bookings that don't add up to zero.
    """

    __tablename__ = "ledger_transactions"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        ForeignKeyConstraint(
            ["organisation_id", "takes_back"],
            ["ledger_transactions.organisation_id", "ledger_transactions.id"],
        ),
        Index(
            "ledger_transactions_cost_id_idx",
            "organisation_id",
            "cost_id",
            unique=True,
            postgresql_where=text("takes_back IS NULL"),
        ),
        CheckConstraint(
            "num_nonnulls(cost_id, order_id, statement_id) = 1",
            name="ledger_transactions_of_check",
        ),
        CheckConstraint(
            "statement_id IS NOT NULL OR num_nonnulls(session_id, station) = 2",
            name="ledger_transactions_session_check",
        ),
        Index(
            "ledger_transactions_statement_id_idx",
            "organisation_id",
            "statement_id",
            unique=True,
            postgresql_where=text("statement_id IS NOT NULL"),
        ),
        Index(
            "ledger_transactions_order_id_idx",
            "organisation_id",
            "order_id",
            unique=True,
            postgresql_where=text("order_id IS NOT NULL"),
        ),
        Index(
            "ledger_transactions_takes_back_idx",
            "organisation_id",
            "takes_back",
            unique=True,
            postgresql_where=text("takes_back IS NOT NULL"),
        ),
        Index(
            "ledger_transactions_organisation_id_session_id_id_idx",
            "organisation_id",
            "session_id",
            "id",
        ),
        Index("ledger_transactions_organisation_id_booked_at_idx", "organisation_id", "booked_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    booked_at: Mapped[datetime] = mapped_column(server_default=func.now())
    session_id: Mapped[UUID | None]
    cost_id: Mapped[UUID | None]
    # The payment order that moved money.
    order_id: Mapped[UUID | None]
    statement_id: Mapped[UUID | None]
    # When the session began, or the month that is settled.
    charged_at: Mapped[datetime]
    # What the session charged.
    kwh: Mapped[Decimal | None] = mapped_column(Numeric)
    # As they were called then.
    site_id: Mapped[UUID]
    site: Mapped[str]
    station: Mapped[str | None]
    currency: Mapped[str]
    takes_back: Mapped[UUID | None]


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "transaction_id"],
            ["ledger_transactions.organisation_id", "ledger_transactions.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "account IN ('drivers', 'revenue', 'tax', 'provider', 'fees', 'shares', 'owners')",
            name="ledger_entries_account_check",
        ),
        CheckConstraint("amount <> 0", name="ledger_entries_amount_check"),
        Index(
            "ledger_entries_organisation_id_transaction_id_idx",
            "organisation_id",
            "transaction_id",
        ),
    )

    organisation_id: Mapped[UUID]
    transaction_id: Mapped[UUID] = mapped_column(primary_key=True)
    account: Mapped[str] = mapped_column(primary_key=True)
    # In hundredths. Above zero is debit, below is credit.
    amount: Mapped[int] = mapped_column(BigInteger)


class Agreement(Base):
    """What the owner of a site gets of what it earns.

    It names the site without pointing at it, because the last month of a site that was deleted
    is still to be settled.
    """

    __tablename__ = "agreements"
    __table_args__ = (
        CheckConstraint("percent BETWEEN 0 AND 100", name="agreements_percent_check"),
        CheckConstraint("per_kwh >= 0", name="agreements_per_kwh_check"),
        CheckConstraint("percent > 0 OR per_kwh > 0", name="agreements_check"),
        Index("agreements_organisation_id_idx", "organisation_id"),
    )

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    site_id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str]
    address: Mapped[str]
    # Of the revenue without the tax.
    percent: Mapped[Decimal] = mapped_column(Numeric)
    # In whole euros or whatever the prices are in.
    per_kwh: Mapped[Decimal] = mapped_column(Numeric)
    # The first one that isn't settled yet, such as 2027-01.
    next_month: Mapped[str]


class Statement(Base):
    """What the owner of a site gets for a month. It is never changed."""

    __tablename__ = "statements"
    __table_args__ = (
        UniqueConstraint("organisation_id", "site_id", "month", "currency"),
        Index("statements_organisation_id_id_idx", "organisation_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    site_id: Mapped[UUID]
    site: Mapped[str]
    month: Mapped[str]
    currency: Mapped[str]
    sessions: Mapped[int]
    kwh: Mapped[Decimal] = mapped_column(Numeric)
    # In hundredths, without the tax. Below zero if more was taken back than earned.
    revenue: Mapped[int] = mapped_column(BigInteger)
    amount: Mapped[int] = mapped_column(BigInteger)
    # As in settlements.Content.
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)


class Payment(Base):
    """What a guest lets be reserved on a card for one session, and what became of it.

    It names the session and the places without pointing at them, like the ledger.
    """

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "session_id"),
        UniqueConstraint("reference"),
        UniqueConstraint("token_hash"),
        CheckConstraint("reserved > 0", name="payments_reserved_check"),
        CheckConstraint(
            "state IN ('open', 'expired', 'reserved', 'released', 'captured', 'failed')",
            name="payments_state_check",
        ),
        CheckConstraint("captured BETWEEN 0 AND reserved", name="payments_check"),
        CheckConstraint("refunded BETWEEN 0 AND captured", name="payments_check1"),
        CheckConstraint("fee >= 0", name="payments_fee_check"),
        CheckConstraint("language IN ('en', 'de')", name="payments_language_check"),
        Index("payments_created_at_idx", "created_at"),
        Index("payments_look_at_idx", "look_at", postgresql_where=text("look_at IS NOT NULL")),
        Index(
            "payments_command_id_idx",
            "organisation_id",
            "command_id",
            postgresql_where=text("command_id IS NOT NULL"),
        ),
        Index(
            "payments_reserved_idx",
            "organisation_id",
            "station_id",
            postgresql_where=text("state = 'reserved'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Where, as it was called then.
    site_id: Mapped[UUID]
    site: Mapped[str]
    station_id: Mapped[UUID]
    station: Mapped[str]
    evse: Mapped[int]
    currency: Mapped[str]
    # In hundredths, like all amounts. While it is open, what should be reserved.
    reserved: Mapped[int] = mapped_column(BigInteger)
    # Until when the guest can pay.
    expires_at: Mapped[datetime]
    state: Mapped[str] = mapped_column(server_default="open")
    # Whoever has the token sees this payment, and can stop charging.
    token_hash: Mapped[bytes]
    # For the invoice: which language it is in, and a name and address if the guest gave them.
    language: Mapped[str] = mapped_column(server_default="en")
    bill_to: Mapped[str | None]
    reserved_at: Mapped[datetime | None]
    # The one that starts charging.
    command_id: Mapped[UUID | None]
    # The guest wants it, or what is reserved has nearly been used up.
    stop_wanted: Mapped[bool] = mapped_column(server_default=text("false"))
    stop_sent_at: Mapped[datetime | None]
    # Stripe has something to say about it.
    told: Mapped[bool] = mapped_column(server_default=text("false"))
    # What Stripe calls the page on which the guest pays.
    reference: Mapped[str | None]
    session_id: Mapped[UUID | None]
    # Firebase's name for the app on the guest's phone, and what the phone was told, see push.py.
    phone: Mapped[str | None]
    phone_told: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    captured: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    refunded: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    # What Stripe keeps for itself.
    fee: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    # What went wrong last, in Stripe's words.
    problem: Mapped[str | None]
    # When there is something to do or to find out. Null if there isn't.
    look_at: Mapped[datetime | None]
    tries: Mapped[int] = mapped_column(server_default=text("0"))


class PaymentOrder(Base):
    """Something that Stripe should do. It is done once, and one after the other."""

    __tablename__ = "payment_orders"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        ForeignKeyConstraint(
            ["organisation_id", "payment_id"],
            ["payments.organisation_id", "payments.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "kind IN ('capture', 'release', 'refund')", name="payment_orders_kind_check"
        ),
        CheckConstraint("amount > 0", name="payment_orders_amount_check"),
        Index(
            "payment_orders_not_done_idx",
            "organisation_id",
            "payment_id",
            unique=True,
            postgresql_where=text("done_at IS NULL"),
        ),
        Index(
            "payment_orders_organisation_id_payment_id_id_idx",
            "organisation_id",
            "payment_id",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    payment_id: Mapped[UUID]
    kind: Mapped[str]
    amount: Mapped[int] = mapped_column(BigInteger)
    ordered_at: Mapped[datetime] = mapped_column(server_default=func.now())
    done_at: Mapped[datetime | None]
    # Why Stripe will never do it, in its own words.
    refused: Mapped[str | None]


class ProviderEntry(Base):
    """What Stripe says it has booked for a payment. Only reconciliation.py brings them in."""

    __tablename__ = "provider_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "payment_id"],
            ["payments.organisation_id", "payments.id"],
            ondelete="CASCADE",
        ),
        Index("provider_entries_organisation_id_payment_id_idx", "organisation_id", "payment_id"),
    )

    # The one that Stripe gave it.
    id: Mapped[str] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    payment_id: Mapped[UUID]
    happened_at: Mapped[datetime]
    kind: Mapped[str]
    # In hundredths of the payment's currency. Below zero if it left the account.
    amount: Mapped[int] = mapped_column(BigInteger)
    fee: Mapped[int] = mapped_column(BigInteger)


class ProviderReading(Base):
    """How far Stripe's list was read. There is one row."""

    __tablename__ = "provider_reading"
    __table_args__ = (CheckConstraint("single", name="provider_reading_single_check"),)

    single: Mapped[bool] = mapped_column(primary_key=True, server_default=text("true"))
    read_until: Mapped[datetime]
    next_at: Mapped[datetime] = mapped_column(server_default=func.now())


class InvoiceDetails(Base):
    """Who the invoices of an organisation are from, and the number of the next one."""

    __tablename__ = "invoice_details"

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str]
    address: Mapped[str]
    tax_number: Mapped[str]
    # What the numbers begin with.
    prefix: Mapped[str]
    # Whoever takes one keeps the row locked, so that no number is missing in the end.
    next_number: Mapped[int] = mapped_column(server_default=text("1"))


class Invoice(Base):
    """What a guest has paid for, or the cancellation of that. None is ever changed."""

    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "number"),
        UniqueConstraint("organisation_id", "cancels"),
        ForeignKeyConstraint(
            ["organisation_id", "cancels"],
            ["invoices.organisation_id", "invoices.id"],
            deferrable=True,
            initially="DEFERRED",
        ),
        CheckConstraint("total <> 0", name="invoices_total_check"),
        CheckConstraint("(cancels IS NULL) = (total > 0)", name="invoices_check"),
        Index("invoices_organisation_id_payment_id_id_idx", "organisation_id", "payment_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    number: Mapped[str]
    payment_id: Mapped[UUID]
    cancels: Mapped[UUID | None]
    issued_at: Mapped[datetime] = mapped_column(server_default=func.now())
    currency: Mapped[str]
    # In hundredths, below zero if it cancels another one. The total contains the tax.
    total: Mapped[int] = mapped_column(BigInteger)
    tax: Mapped[int] = mapped_column(BigInteger)
    # As in invoices.Content.
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ChargingPlan(Base):
    """When the car of a session should charge. waiting.py works it out every few minutes."""

    __tablename__ = "charging_plans"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "session_id"],
            ["charging_sessions.organisation_id", "charging_sessions.id"],
            ondelete="CASCADE",
        ),
        Index("charging_plans_organisation_id_session_id_idx", "organisation_id", "session_id"),
    )

    session_id: Mapped[UUID] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    planned_at: Mapped[datetime]
    # Then it doesn't count any more.
    until: Mapped[datetime]
    # The most that the car should get from each phase now. Null for all there is.
    amps: Mapped[int | None]
    # What it should give back on each phase now. Then it gets nothing.
    returns: Mapped[int] = mapped_column(server_default=text("0"))
    # Whether it gets power before the others, because it would leave without enough.
    comes_first: Mapped[bool] = mapped_column(server_default=text("false"))
    # The most it has shown to take, and from which phases of the circuit.
    car_amps: Mapped[int]
    car_phases: Mapped[str]
    # What it should get in each quarter of an hour, from this one on.
    starts_at: Mapped[datetime]
    quarters: Mapped[list[int]] = mapped_column(ARRAY(Integer))


class AuthorityRow(Base):
    """What signs the certificates of an organisation's stations, see certificates.py."""

    __tablename__ = "authorities"

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    root: Mapped[str]
    certificate: Mapped[str]
    # Encrypted. That of the root isn't kept.
    key: Mapped[bytes]
    made_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ContractAuthority(Base):
    """What signs the contracts of an organisation's cars."""

    __tablename__ = "contract_authorities"

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("authorities.organisation_id", ondelete="CASCADE"), primary_key=True
    )
    root: Mapped[str]
    certificate: Mapped[str]
    # Encrypted. That of the root isn't kept.
    key: Mapped[bytes]
    made_at: Mapped[datetime] = mapped_column(server_default=func.now())


class StationCertificate(Base):
    """What a station has got for Plug and Charge. The gateway looks after it."""

    __tablename__ = "station_certificates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "station_id"],
            ["stations.organisation_id", "stations.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "refused IN ('root', 'request', 'certificate', 'look')",
            name="station_certificates_refused_check",
        ),
        CheckConstraint(
            "(serial IS NULL) = (until IS NULL) AND (serial IS NULL) = (issued_at IS NULL)",
            name="station_certificates_check",
        ),
        CheckConstraint("(refused IS NULL) = (answer IS NULL)", name="station_certificates_check1"),
        Index(
            "station_certificates_organisation_id_station_id_idx", "organisation_id", "station_id"
        ),
    )

    station_id: Mapped[UUID] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("authorities.organisation_id", ondelete="CASCADE")
    )
    looked_at: Mapped[datetime | None]
    has_root: Mapped[bool] = mapped_column(server_default=text("false"))
    # The last one that was signed for it, and when the station took it.
    serial: Mapped[str | None]
    until: Mapped[datetime | None]
    issued_at: Mapped[datetime | None]
    installed_at: Mapped[datetime | None]
    # The step that the station didn't do, and what it said.
    refused: Mapped[str | None]
    answer: Mapped[str | None]


class ReturnOrder(Base):
    """What the car of a session is asked to give back now, see returning.py."""

    __tablename__ = "return_orders"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "session_id"],
            ["charging_sessions.organisation_id", "charging_sessions.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("amps >= 0", name="return_orders_amps_check"),
        CheckConstraint("watts >= 0", name="return_orders_watts_check"),
        Index("return_orders_organisation_id_session_id_idx", "organisation_id", "session_id"),
        Index(
            "return_orders_station_id_idx", "station_id", postgresql_where=text("told_at IS NULL")
        ),
    )

    session_id: Mapped[UUID] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID]
    # On each phase, and all of it. Nothing: to stop.
    amps: Mapped[int]
    watts: Mapped[int]
    until: Mapped[datetime]
    asked_at: Mapped[datetime]
    # When it answered. Until then it may give what it was asked for before.
    told_at: Mapped[datetime | None]
    before_amps: Mapped[int] = mapped_column(server_default=text("0"))
    refusal: Mapped[str | None]


class PowerReason(Base):
    """What a car may take from this moment on, and why. balancing.py writes it."""

    __tablename__ = "power_reasons"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "session_id"],
            ["charging_sessions.organisation_id", "charging_sessions.id"],
            ondelete="CASCADE",
        ),
    )

    session_id: Mapped[UUID] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    # As in reasons.py.
    reason: Mapped[str]
    # From each phase. Null if nobody limits it.
    amps: Mapped[int | None]
    # How many phases the car uses, as far as it has shown.
    phases: Mapped[int]
    # The name of the circuit that is full, as it was called then.
    circuit: Mapped[str | None]
    # How many cars share it, and what everything else there counts with.
    cars: Mapped[int]
    others: Mapped[int]
    # Whether it came before the others, and how many of those cars came before it.
    comes_first: Mapped[bool] = mapped_column(server_default=text("false"))
    first: Mapped[int] = mapped_column(server_default=text("0"))


class MeterReading(Base):
    """What the meter said at one moment of a session."""

    __tablename__ = "meter_readings"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "session_id"],
            ["charging_sessions.organisation_id", "charging_sessions.id"],
            ondelete="CASCADE",
        ),
    )

    organisation_id: Mapped[UUID]
    session_id: Mapped[UUID] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(primary_key=True)
    energy_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    power_w: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    # What went the other way, by a meter of its own.
    returned_wh: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    returned_w: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    soc: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))


class StationCommand(Base):
    """Something a person tells a station to do, and what the station said to it."""

    __tablename__ = "station_commands"
    __table_args__ = (
        _of_station(),
        Index("station_commands_organisation_id_station_id_idx", "organisation_id", "station_id"),
        Index("station_commands_asked_by_idx", "asked_by"),
        Index(
            "station_commands_card_number_idx",
            "station_id",
            "card_number",
            unique=True,
            postgresql_where=text("card_number IS NOT NULL"),
        ),
        ForeignKeyConstraint(
            ["organisation_id", "bulk_id"],
            ["bulk_commands.organisation_id", "bulk_commands.id"],
            ondelete="CASCADE",
        ),
        Index(
            "station_commands_bulk_id_idx",
            "bulk_id",
            "status",
            postgresql_where=text("bulk_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID]
    command: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(server_default="waiting")
    answer: Mapped[str | None]
    asked_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # A command to start stands in for a card, with a number of its own.
    card_number: Mapped[str | None]
    bulk_id: Mapped[UUID | None]
    # For one of many: when its turn came.
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Reservation(Base):
    """A charging point that a station keeps for a card. It has the id of the command for it."""

    __tablename__ = "reservations"
    __table_args__ = (
        _of_station(),
        ForeignKeyConstraint(
            ["organisation_id", "card_id"],
            ["cards.organisation_id", "cards.id"],
            ondelete="SET NULL (card_id)",
        ),
        Index("reservations_organisation_id_station_id_idx", "organisation_id", "station_id"),
        Index("reservations_organisation_id_card_id_idx", "organisation_id", "card_id"),
    )

    id: Mapped[UUID] = mapped_column(
        ForeignKey("station_commands.id", ondelete="CASCADE"), primary_key=True
    )
    # What stations call it.
    number: Mapped[int] = mapped_column(Identity(always=True), unique=True)
    organisation_id: Mapped[UUID]
    station_id: Mapped[UUID]
    evse: Mapped[int]
    card_id: Mapped[UUID | None]
    until: Mapped[datetime]
    # Before that, because it was used, cancelled or dropped by the station.
    ended_at: Mapped[datetime | None]


class BulkCommand(Base):
    """A command for many stations. Each of them has a StationCommand of its own."""

    __tablename__ = "bulk_commands"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        Index("bulk_commands_asked_by_idx", "asked_by"),
        Index("bulk_commands_unfinished_idx", "id", postgresql_where=text("finished_at IS NULL")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    command: Mapped[dict[str, Any]] = mapped_column(JSONB)
    asked_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    stopped_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class FirmwareCampaign(Base):
    """A new firmware for all stations of a model, in waves."""

    __tablename__ = "firmware_campaigns"
    __table_args__ = (
        CheckConstraint("wait_hours >= 0", name="firmware_campaigns_wait_hours_check"),
        CheckConstraint("most_failures > 0", name="firmware_campaigns_most_failures_check"),
        CheckConstraint(
            "paused_for IN ('person', 'failures')", name="firmware_campaigns_paused_for_check"
        ),
        CheckConstraint(
            "(paused_at IS NULL) = (paused_for IS NULL)", name="firmware_campaigns_paused_check"
        ),
        UniqueConstraint("organisation_id", "id"),
        Index(
            "firmware_campaigns_running_idx",
            "organisation_id",
            "vendor",
            "model",
            unique=True,
            postgresql_where=text("finished_at IS NULL"),
        ),
        Index("firmware_campaigns_started_by_idx", "started_by"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    vendor: Mapped[str]
    model: Mapped[str]
    # What a station says it has once it is done.
    version: Mapped[str]
    address: Mapped[str]
    # The share of the stations that have had their turn at the end of each, in percent.
    waves: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    wait_hours: Mapped[int]
    most_failures: Mapped[int]
    wave: Mapped[int] = mapped_column(server_default="0")
    wave_ended_at: Mapped[datetime | None]
    # Those that somebody has seen and gone on in spite of.
    known_failures: Mapped[int] = mapped_column(server_default="0")
    started_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    paused_at: Mapped[datetime | None]
    paused_for: Mapped[str | None]
    stopped_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class FirmwareUpdate(Base):
    """How far a station is with the firmware of a campaign."""

    __tablename__ = "firmware_updates"
    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'asked', 'downloading', 'installing', 'done', 'failed',"
            " 'cancelled')",
            name="firmware_updates_status_check",
        ),
        CheckConstraint(
            "(status = 'failed') = (failure IS NOT NULL)", name="firmware_updates_failure_check"
        ),
        ForeignKeyConstraint(
            ["organisation_id", "campaign_id"],
            ["firmware_campaigns.organisation_id", "firmware_campaigns.id"],
            ondelete="CASCADE",
        ),
        _of_station(),
        Index("firmware_updates_campaign_id_place_idx", "campaign_id", "place"),
        Index("firmware_updates_organisation_id_station_id_idx", "organisation_id", "station_id"),
        Index("firmware_updates_command_id_idx", "command_id"),
    )

    campaign_id: Mapped[UUID] = mapped_column(primary_key=True)
    station_id: Mapped[UUID] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    # Its turn, by chance.
    place: Mapped[int]
    status: Mapped[str] = mapped_column(server_default="waiting")
    failure: Mapped[str | None]
    # The station's own word for it.
    answer: Mapped[str | None]
    command_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("station_commands.id", ondelete="SET NULL")
    )
    asked_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]


class ModelSetting(Base):
    """What a setting should be at all stations of a model."""

    __tablename__ = "model_settings"

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    vendor: Mapped[str] = mapped_column(primary_key=True)
    model: Mapped[str] = mapped_column(primary_key=True)
    # As the station calls it. In OCPP 2.0.1: component.variable.
    name: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]


class StationSetting(Base):
    """What a station last said about a setting."""

    __tablename__ = "station_settings"
    __table_args__ = (
        CheckConstraint("known OR value IS NULL", name="station_settings_value_check"),
        CheckConstraint(
            "answer IS NULL OR asked_at IS NOT NULL", name="station_settings_answer_check"
        ),
        _of_station(),
        Index("station_settings_organisation_id_station_id_idx", "organisation_id", "station_id"),
    )

    station_id: Mapped[UUID] = mapped_column(primary_key=True)
    organisation_id: Mapped[UUID]
    name: Mapped[str] = mapped_column(primary_key=True)
    # Whether the station has such a setting.
    known: Mapped[bool]
    value: Mapped[str | None]
    read_at: Mapped[datetime]
    # Since when it should be set to what it should be, until the station says that it is.
    asked_at: Mapped[datetime | None]
    # The station's own word for it.
    answer: Mapped[str | None]


class Alarm(Base):
    """Something that is wrong at a station, or at a whole site. The server closes it once it is
    over."""

    __tablename__ = "alarms"
    __table_args__ = (
        _of_station(),
        ForeignKeyConstraint(
            ["organisation_id", "site_id"],
            ["sites.organisation_id", "sites.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("organisation_id", "id"),
        Index("alarms_organisation_id_station_id_idx", "organisation_id", "station_id"),
        Index("alarms_organisation_id_site_id_idx", "organisation_id", "site_id"),
        Index("alarms_taken_by_idx", "taken_by"),
        # Each thing that is wrong has one open alarm.
        Index(
            "alarms_open_idx",
            "organisation_id",
            "kind",
            "site_id",
            "station_id",
            unique=True,
            postgresql_nulls_not_distinct=True,
            postgresql_where=text("closed_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    kind: Mapped[str]
    site_id: Mapped[UUID]
    # Null for the whole site.
    station_id: Mapped[UUID | None]
    detail: Mapped[str | None]
    since: Mapped[datetime]
    raised_at: Mapped[datetime] = mapped_column(server_default=func.now())
    closed_at: Mapped[datetime | None]
    # Who takes care of it.
    taken_at: Mapped[datetime | None]
    taken_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    emailed_at: Mapped[datetime | None]


class Ticket(Base):
    """Work at a station or a site: a repair, maintenance, an installation."""

    __tablename__ = "tickets"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "number"),
        # An alarm has one ticket at most.
        UniqueConstraint("organisation_id", "alarm_id"),
        CheckConstraint("(state = 'done') = (done_at IS NOT NULL)", name="tickets_done_check"),
        ForeignKeyConstraint(
            ["organisation_id", "site_id"],
            ["sites.organisation_id", "sites.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "station_id"],
            ["stations.organisation_id", "stations.id"],
            ondelete="SET NULL (station_id)",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "alarm_id"],
            ["alarms.organisation_id", "alarms.id"],
            ondelete="SET NULL (alarm_id)",
        ),
        # Who leaves the organisation has no tickets there any more.
        ForeignKeyConstraint(
            ["organisation_id", "assigned_to"],
            ["memberships.organisation_id", "memberships.user_id"],
            ondelete="SET NULL (assigned_to)",
        ),
        Index("tickets_organisation_id_site_id_idx", "organisation_id", "site_id"),
        Index("tickets_organisation_id_station_id_idx", "organisation_id", "station_id"),
        Index("tickets_organisation_id_assigned_to_idx", "organisation_id", "assigned_to"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    # What people call it, from 1 in each organisation.
    number: Mapped[int]
    title: Mapped[str]
    description: Mapped[str | None]
    kind: Mapped[str]
    priority: Mapped[str]
    state: Mapped[str] = mapped_column(server_default=text("'open'"))
    site_id: Mapped[UUID]
    station_id: Mapped[UUID | None]
    # What it was made for, if an alarm was the reason.
    alarm_id: Mapped[UUID | None]
    due_on: Mapped[date | None]
    assigned_to: Mapped[UUID | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    done_at: Mapped[datetime | None]


class TicketEntry(Base):
    """Something that happened to a ticket. The server can't change it afterwards."""

    __tablename__ = "ticket_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "ticket_id"],
            ["tickets.organisation_id", "tickets.id"],
            ondelete="CASCADE",
        ),
        Index(
            "ticket_entries_organisation_id_ticket_id_id_idx", "organisation_id", "ticket_id", "id"
        ),
        UniqueConstraint("organisation_id", "ticket_id", "sent_as"),
        Index("ticket_entries_by_id_idx", "by_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    ticket_id: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None]
    # The id that whoever sent it gave it, so that it can be sent again.
    sent_as: Mapped[UUID | None]
    # What was changed: its name, with the value before and after.
    changes: Mapped[dict[str, list[str | None]]] = mapped_column(JSONB, server_default=text("'{}'"))


class Checklist(Base):
    """What has to be checked, for tickets to come."""

    __tablename__ = "checklists"
    __table_args__ = (UniqueConstraint("organisation_id", "name"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    # Each with its text, the kind of answer, a unit, and whether it is required.
    steps: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)


class TicketChecklist(Base):
    """A ticket's own copy of a checklist."""

    __tablename__ = "ticket_checklists"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "ticket_id", "name"),
        ForeignKeyConstraint(
            ["organisation_id", "ticket_id"],
            ["tickets.organisation_id", "tickets.id"],
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    ticket_id: Mapped[UUID]
    name: Mapped[str]


class TicketStep(Base):
    """A step of a ticket's checklist, with its answer. The server can change only the answer."""

    __tablename__ = "ticket_steps"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        UniqueConstraint("organisation_id", "checklist_id", "position"),
        CheckConstraint(
            "(value IS NULL) = (answered_at IS NULL)", name="ticket_steps_answered_check"
        ),
        ForeignKeyConstraint(
            ["organisation_id", "checklist_id"],
            ["ticket_checklists.organisation_id", "ticket_checklists.id"],
            ondelete="CASCADE",
        ),
        Index("ticket_steps_answered_by_idx", "answered_by"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    checklist_id: Mapped[UUID]
    position: Mapped[int]
    text: Mapped[str]
    answer: Mapped[str]
    unit: Mapped[str | None]
    required: Mapped[bool]
    value: Mapped[bool | float | str | None] = mapped_column(JSONB(none_as_null=True))
    answered_at: Mapped[datetime | None]
    answered_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class TicketPhoto(Base):
    """A photo on a ticket, as JPEG, and a small one for lists."""

    __tablename__ = "ticket_photos"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "ticket_id"],
            ["tickets.organisation_id", "tickets.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "step_id"],
            ["ticket_steps.organisation_id", "ticket_steps.id"],
            ondelete="CASCADE",
        ),
        Index("ticket_photos_organisation_id_ticket_id_idx", "organisation_id", "ticket_id"),
        Index("ticket_photos_organisation_id_step_id_idx", "organisation_id", "step_id"),
        Index("ticket_photos_by_id_idx", "by_id"),
    )

    organisation_id: Mapped[UUID] = mapped_column(primary_key=True)
    # Made by whoever sends it, so that it can be sent again without being there twice.
    id: Mapped[UUID] = mapped_column(primary_key=True)
    ticket_id: Mapped[UUID]
    # The step of a checklist that it belongs to.
    step_id: Mapped[UUID | None]
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    width: Mapped[int]
    height: Mapped[int]
    image: Mapped[bytes]
    small: Mapped[bytes]


class Part(Base):
    """A kind of spare part. One that was deleted stays, because movements tell of it."""

    __tablename__ = "parts"
    __table_args__ = (
        CheckConstraint("few >= 0", name="parts_few_check"),
        UniqueConstraint("organisation_id", "id"),
        Index(
            "parts_name_idx",
            "organisation_id",
            "name",
            unique=True,
            postgresql_where=text("gone_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    # The manufacturer's.
    number: Mapped[str | None]
    # With this many or fewer left it is running out.
    few: Mapped[int | None]
    gone_at: Mapped[datetime | None]


class PartPlace(Base):
    """Where spare parts are, such as a store or a van."""

    __tablename__ = "part_places"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        Index(
            "part_places_name_idx",
            "organisation_id",
            "name",
            unique=True,
            postgresql_where=text("gone_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    name: Mapped[str]
    gone_at: Mapped[datetime | None]


class PartMovement(Base):
    """Spare parts that came, went or were counted. The server can't change it afterwards."""

    __tablename__ = "part_movements"
    __table_args__ = (
        CheckConstraint(
            """
            CASE kind
                WHEN 'arrived' THEN change > 0
                WHEN 'removed' THEN change < 0
                WHEN 'counted' THEN true
                WHEN 'moved' THEN change < 0
                WHEN 'used' THEN change < 0
                WHEN 'returned' THEN change > 0
                ELSE false
            END
            AND (kind = 'moved') = (to_place_id IS NOT NULL)
            AND (kind = 'returned') = (undoes IS NOT NULL)
            AND to_place_id IS DISTINCT FROM place_id
            """,
            name="part_movements_kind_check",
        ),
        UniqueConstraint("organisation_id", "undoes"),
        ForeignKeyConstraint(
            ["organisation_id", "part_id"],
            ["parts.organisation_id", "parts.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "place_id"],
            ["part_places.organisation_id", "part_places.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "to_place_id"],
            ["part_places.organisation_id", "part_places.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "ticket_id"],
            ["tickets.organisation_id", "tickets.id"],
            ondelete="SET NULL (ticket_id)",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "undoes"],
            ["part_movements.organisation_id", "part_movements.id"],
            ondelete="CASCADE",
        ),
        Index("part_movements_organisation_id_part_id_at_idx", "organisation_id", "part_id", "at"),
        Index("part_movements_organisation_id_place_id_idx", "organisation_id", "place_id"),
        Index("part_movements_organisation_id_to_place_id_idx", "organisation_id", "to_place_id"),
        Index("part_movements_organisation_id_ticket_id_idx", "organisation_id", "ticket_id"),
        Index("part_movements_by_id_idx", "by_id"),
    )

    organisation_id: Mapped[UUID] = mapped_column(primary_key=True)
    # Made by whoever sends it, so that it can be sent again without happening twice.
    id: Mapped[UUID] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    by_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str]
    part_id: Mapped[UUID]
    place_id: Mapped[UUID]
    # At the place. A move adds as many to the other one.
    change: Mapped[int]
    to_place_id: Mapped[UUID | None]
    ticket_id: Mapped[UUID | None]
    # The use that it gives back.
    undoes: Mapped[UUID | None]
    note: Mapped[str | None]


class Partner(Base):
    """Another network that our drivers may charge at, or whose drivers may charge at ours."""

    __tablename__ = "partners"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        CheckConstraint(
            "state IN ('invited', 'connecting', 'connected', 'ended')", name="partners_state_check"
        ),
        CheckConstraint(
            "state <> 'connected' OR (token_hash IS NOT NULL AND their_token IS NOT NULL"
            " AND versions_url IS NOT NULL AND version IS NOT NULL)",
            name="partners_connected_check",
        ),
        CheckConstraint(
            "state <> 'ended' OR (token_hash IS NULL AND their_token IS NULL)",
            name="partners_ended_check",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    # What we call it.
    name: Mapped[str]
    state: Mapped[str]
    # Of the token that it shows us.
    token_hash: Mapped[bytes | None] = mapped_column(unique=True)
    # The token that we show it, encrypted.
    their_token: Mapped[bytes | None]
    versions_url: Mapped[str | None]
    version: Mapped[str | None]
    # What it offers and who it is, as it said it: see roaming/handshake.py.
    endpoints: Mapped[list[dict[str, str]]] = mapped_column(JSONB, server_default=text("'[]'"))
    roles: Mapped[list[dict[str, str]]] = mapped_column(JSONB, server_default=text("'[]'"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    connected_at: Mapped[datetime | None]
    # What changed until then was sent to it. Before the first time, it fetches everything itself.
    pushed_until: Mapped[datetime | None]
    # When it gets the next news, and how often it couldn't be reached since the last time.
    push_at: Mapped[datetime] = mapped_column(server_default=func.now())
    push_failures: Mapped[int] = mapped_column(server_default=text("0"))
    # When it is asked for all of these again.
    tokens_at: Mapped[datetime] = mapped_column(server_default=func.now())
    locations_at: Mapped[datetime] = mapped_column(server_default=func.now())
    tariffs_at: Mapped[datetime] = mapped_column(server_default=func.now())
    sessions_at: Mapped[datetime] = mapped_column(server_default=func.now())
    cdrs_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Of these only what changed since then is asked for.
    sessions_until: Mapped[datetime | None]
    cdrs_until: Mapped[datetime | None]

    @property
    def reachable(self) -> bool:
        return self.state != "connected" or not self.push_failures


class PartnerToken(Base):
    """A card or an app that a driver of a partner charges with."""

    __tablename__ = "partner_tokens"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "type IN ('AD_HOC_USER', 'APP_USER', 'EMAID', 'OTHER', 'RFID')",
            name="partner_tokens_type_check",
        ),
        CheckConstraint(
            "whitelist IN ('ALWAYS', 'ALLOWED', 'ALLOWED_OFFLINE', 'NEVER')",
            name="partner_tokens_whitelist_check",
        ),
        Index("partner_tokens_uid_idx", "organisation_id", "uid"),
    )

    organisation_id: Mapped[UUID] = mapped_column(primary_key=True)
    partner_id: Mapped[UUID] = mapped_column(primary_key=True)
    # Whose it is: a partner can speak for several parties.
    country_code: Mapped[str] = mapped_column(primary_key=True)
    party_id: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(primary_key=True)
    # What the station reads, in upper case.
    uid: Mapped[str] = mapped_column(primary_key=True)
    valid: Mapped[bool]
    # Whether we may decide ourselves: see gateway/visitors.py.
    whitelist: Mapped[str]
    # All of it, as in roaming.tokens.Token.
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # By the partner's clock, and by ours.
    changed_at: Mapped[datetime]
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PartnerObject(Base):
    """A location or tariff of a partner, or a session of one of our drivers, as it said it."""

    __tablename__ = "partner_objects"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "kind IN ('location', 'tariff', 'session')", name="partner_objects_kind_check"
        ),
    )

    organisation_id: Mapped[UUID] = mapped_column(primary_key=True)
    partner_id: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(primary_key=True)
    # Whose it is: a partner can speak for several parties.
    country_code: Mapped[str] = mapped_column(primary_key=True)
    party_id: Mapped[str] = mapped_column(primary_key=True)
    # In lower case, because OCPI doesn't care. The body has it as the partner writes it.
    id: Mapped[str] = mapped_column(primary_key=True)
    # As in roaming/theirs.py.
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # By the partner's clock, and by ours.
    changed_at: Mapped[datetime]
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PartnerBill(Base):
    """What a partner wants for a session of one of our drivers, or takes back. It never changes.

    It stays when the partner, the card or the vehicle is deleted.
    """

    __tablename__ = "partner_bills"
    __table_args__ = (
        UniqueConstraint("organisation_id", "country_code", "party_id", "number"),
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="SET NULL (partner_id)",
        ),
        ForeignKeyConstraint(
            ["organisation_id", "card_id"],
            ["cards.organisation_id", "cards.id"],
            ondelete="SET NULL (card_id)",
        ),
        _of_vehicle(),
        Index("partner_bills_id_idx", "organisation_id", "id"),
        Index(
            "partner_bills_credits_idx",
            "organisation_id",
            "country_code",
            "party_id",
            "credits",
            postgresql_where=text("credits IS NOT NULL"),
        ),
        Index("partner_bills_partner_idx", "organisation_id", "partner_id"),
        Index("partner_bills_card_idx", "organisation_id", "card_id"),
        Index("partner_bills_vehicle_idx", "organisation_id", "vehicle_id"),
        Index(
            "partner_bills_session_idx",
            "organisation_id",
            "country_code",
            "party_id",
            "session_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE")
    )
    partner_id: Mapped[UUID | None]
    # What we called it then.
    partner: Mapped[str]
    country_code: Mapped[str]
    party_id: Mapped[str]
    # The partner's id of it, of the session, and of the bill that this one takes back. In lower
    # case, because OCPI doesn't care.
    number: Mapped[str]
    session_id: Mapped[str | None]
    credits: Mapped[str | None]
    began_at: Mapped[datetime]
    ended_at: Mapped[datetime]
    card_id: Mapped[UUID | None]
    # The one that the card belonged to when the bill came.
    vehicle_id: Mapped[UUID | None]
    kwh: Mapped[Decimal] = mapped_column(Numeric)
    currency: Mapped[str]
    # Below zero if it takes back another one.
    net: Mapped[Decimal] = mapped_column(Numeric)
    gross: Mapped[Decimal | None] = mapped_column(Numeric)
    # What is wrong with it, what it should be, and why that isn't known: see their_bills.py.
    problems: Mapped[list[str]] = mapped_column(ARRAY(Text))
    expected_net: Mapped[Decimal | None] = mapped_column(Numeric)
    unchecked: Mapped[str | None]
    # As in roaming/theirs.py.
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PartnerPermission(Base):
    """A driver of a partner was allowed to charge. The bill to the partner says how."""

    __tablename__ = "partner_permissions"
    __table_args__ = (
        UniqueConstraint("organisation_id", "id"),
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="SET NULL (partner_id)",
        ),
        _of_station(),
        CheckConstraint(
            "method IN ('AUTH_REQUEST', 'COMMAND', 'WHITELIST')",
            name="partner_permissions_method_check",
        ),
        Index(
            "partner_permissions_station_idx", "organisation_id", "station_id", "uid", "given_at"
        ),
        Index("partner_permissions_partner_idx", "organisation_id", "partner_id"),
        Index(
            "partner_permissions_open_idx",
            "organisation_id",
            "id",
            postgresql_where=text("NOT settled"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    partner_id: Mapped[UUID | None]
    station_id: Mapped[UUID]
    # The token as it was then.
    country_code: Mapped[str]
    party_id: Mapped[str]
    type: Mapped[str]
    uid: Mapped[str]
    contract_id: Mapped[str]
    # Whether the partner was asked, its saved token was enough, or it told us to start.
    method: Mapped[str]
    command_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("station_commands.id", ondelete="SET NULL"), unique=True
    )
    # What the partner calls its yes.
    reference: Mapped[str | None]
    # The site and the station as they were then, see roaming/shown.py. The bill says it so.
    place: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Whether its session is over and the partner has the bill, as far as is known.
    settled: Mapped[bool] = mapped_column(server_default=text("false"))
    given_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PartnerCommand(Base):
    """A command that a partner gave, with the id of the one for the station."""

    __tablename__ = "partner_commands"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="CASCADE",
        ),
        Index("partner_commands_partner_idx", "organisation_id", "partner_id"),
        Index("partner_commands_open_idx", "answer_at", postgresql_where=text("NOT answered")),
    )

    id: Mapped[UUID] = mapped_column(
        ForeignKey("station_commands.id", ondelete="CASCADE"), primary_key=True
    )
    organisation_id: Mapped[UUID]
    partner_id: Mapped[UUID]
    # Whose driver it is about.
    country_code: Mapped[str]
    party_id: Mapped[str]
    # Where the partner wants to hear what the station said.
    response_url: Mapped[str]
    answer_at: Mapped[datetime] = mapped_column(server_default=func.now())
    failures: Mapped[int] = mapped_column(server_default=text("0"))
    # Or given up.
    answered: Mapped[bool] = mapped_column(server_default=text("false"))


class PartnerOrder(Base):
    """A command that we gave a partner, for one of our cards at its stations."""

    __tablename__ = "partner_orders"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="CASCADE",
        ),
        Index("partner_orders_partner_idx", "organisation_id", "partner_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    organisation_id: Mapped[UUID]
    partner_id: Mapped[UUID]
    # As in roaming.orders.PartnerCommandIn.
    command: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # What the partner said at once, and what its station said later. In OCPI's words.
    response: Mapped[str | None]
    result: Mapped[str | None]
    message: Mapped[str | None]
    # After this nothing more is to be expected.
    answer_by: Mapped[datetime]


class RoamingObject(Base):
    """Something as partners are shown it, to notice when it changes.

    Sessions and bills (`cdr`) are only for the partner whose driver it was. A bill never changes.
    A `token` is one of our cards.
    """

    __tablename__ = "roaming_objects"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('location', 'evse', 'tariff', 'session', 'cdr', 'token')",
            name="roaming_objects_kind_check",
        ),
        CheckConstraint(
            "(kind IN ('session', 'cdr')) = (partner_id IS NOT NULL)",
            name="roaming_objects_partner_check",
        ),
        CheckConstraint(
            "(kind = 'cdr') = (session_id IS NOT NULL)", name="roaming_objects_session_check"
        ),
        ForeignKeyConstraint(
            ["organisation_id", "partner_id"],
            ["partners.organisation_id", "partners.id"],
            ondelete="CASCADE",
        ),
        Index(
            "roaming_objects_partner_idx",
            "organisation_id",
            "partner_id",
            postgresql_where=text("partner_id IS NOT NULL"),
        ),
        Index(
            "roaming_objects_session_idx",
            "organisation_id",
            "session_id",
            postgresql_where=text("session_id IS NOT NULL"),
        ),
        Index(
            "roaming_objects_active_idx",
            "organisation_id",
            "id",
            postgresql_where=text("kind = 'session' AND body->>'status' = 'ACTIVE'"),
        ),
        CheckConstraint(
            "(kind = 'evse') = (location_id IS NOT NULL)", name="roaming_objects_location_check"
        ),
        Index(
            "roaming_objects_location_idx",
            "organisation_id",
            "location_id",
            postgresql_where=text("location_id IS NOT NULL"),
        ),
        Index("roaming_objects_updated_idx", "organisation_id", "updated_at"),
    )

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(primary_key=True)
    id: Mapped[UUID] = mapped_column(primary_key=True)
    # Where a charging point is.
    location_id: Mapped[UUID | None]
    partner_id: Mapped[UUID | None]
    # Of a bill: what it is for, and the cost that it says. None of them points at anything,
    # because a bill stays.
    session_id: Mapped[UUID | None]
    cost_id: Mapped[UUID | None]
    # Without the ids and times, which are added when it is sent.
    body: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Partners who had it have to be told that it is gone.
    removed: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=text("clock_timestamp()"))
    updated_at: Mapped[datetime] = mapped_column(server_default=text("clock_timestamp()"))
