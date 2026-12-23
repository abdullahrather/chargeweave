"""Accounts, sessions, email links and rate limits."""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            email text NOT NULL UNIQUE,
            name text NOT NULL,
            password_hash text NOT NULL,
            locale text NOT NULL CHECK (locale IN ('en', 'de')),
            email_verified_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE sessions (
            token_hash bytea PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
            device_name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON sessions (user_id)")
    op.execute("""
        CREATE TABLE email_tokens (
            token_hash bytea PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
            purpose text NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON email_tokens (user_id)")
    op.execute("""
        CREATE UNLOGGED TABLE rate_limits (
            key_hash bytea PRIMARY KEY,
            tries integer NOT NULL,
            window_ends_at timestamptz NOT NULL
        )
    """)
    op.execute("""
        GRANT SELECT, INSERT, UPDATE, DELETE
        ON users, sessions, email_tokens, rate_limits TO chargeweave_app
    """)


def downgrade() -> None:
    op.execute("DROP TABLE rate_limits, email_tokens, sessions, users")
