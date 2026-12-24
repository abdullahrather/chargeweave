"""Passkeys, next to the password."""

from alembic import op

revision = "0070"
down_revision = "0069"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE passkeys (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            credential_id bytea NOT NULL UNIQUE,
            user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
            public_key bytea NOT NULL,
            sign_count bigint NOT NULL,
            name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            last_used_at timestamptz
        )
    """)
    op.execute("CREATE INDEX ON passkeys (user_id)")
    op.execute("""
        GRANT SELECT, INSERT, DELETE, UPDATE (sign_count, last_used_at) ON passkeys
        TO chargeweave_app
    """)
    op.execute("""
        CREATE TABLE passkey_challenges (
            challenge_hash bytea PRIMARY KEY,
            purpose text NOT NULL CHECK (purpose IN ('add', 'sign_in', 'confirm')),
            user_id uuid REFERENCES users ON DELETE CASCADE,
            expires_at timestamptz NOT NULL,
            CHECK ((purpose = 'sign_in') = (user_id IS NULL))
        )
    """)
    op.execute("CREATE INDEX ON passkey_challenges (user_id)")
    op.execute("GRANT SELECT, INSERT, DELETE ON passkey_challenges TO chargeweave_app")
    op.execute("ALTER TABLE sessions ADD COLUMN confirmed_at timestamptz NOT NULL DEFAULT now()")
    op.execute("UPDATE sessions SET confirmed_at = created_at")


def downgrade() -> None:
    op.execute("ALTER TABLE sessions DROP COLUMN confirmed_at")
    op.execute("DROP TABLE passkey_challenges, passkeys")
