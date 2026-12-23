"""The database tables. Migrations create them; a test checks that both agree."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, LargeBinary, Text, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {  # noqa: RUF012  # SQLAlchemy's own way to set it
        str: Text,
        bytes: LargeBinary,
        datetime: DateTime(timezone=True),
    }


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("locale IN ('en', 'de')", name="users_locale_check"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    # Stored trimmed and in lower case, so one address can't sign up twice.
    email: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    password_hash: Mapped[str]
    locale: Mapped[str]
    email_verified_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Session(Base):
    """A signed-in browser or app. Only a hash of its token is stored."""

    __tablename__ = "sessions"
    __table_args__ = (Index("sessions_user_id_idx", "user_id"),)

    token_hash: Mapped[bytes] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    device_name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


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


class RateLimit(Base):
    """How often something was tried in the current time window."""

    __tablename__ = "rate_limits"
    # Fast to write; a database crash only resets the counts.
    __table_args__ = ({"prefixes": ["UNLOGGED"]},)

    # A hash, so no email or network addresses pile up here.
    key_hash: Mapped[bytes] = mapped_column(primary_key=True)
    tries: Mapped[int]
    window_ends_at: Mapped[datetime]
