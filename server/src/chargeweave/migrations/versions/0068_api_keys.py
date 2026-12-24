"""API keys: programs of an organisation, which have a role like its members."""

from alembic import op

revision = "0068"
down_revision = "0067"


def upgrade() -> None:
    # A key acts as a user without an address: nobody can sign in as it or write to it, and what it
    # did still has its name when the key is gone.
    op.execute("""
        ALTER TABLE users
            ALTER COLUMN email DROP NOT NULL,
            ALTER COLUMN password_hash DROP NOT NULL,
            ADD CONSTRAINT users_password_check CHECK (email IS NOT NULL OR password_hash IS NULL)
    """)
    op.execute("""
        CREATE TABLE api_keys (
            user_id uuid PRIMARY KEY,
            organisation_id uuid NOT NULL,
            token_hash bytea NOT NULL UNIQUE,
            begins text NOT NULL,
            created_by uuid REFERENCES users ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            last_used_at timestamptz,
            FOREIGN KEY (organisation_id, user_id) REFERENCES memberships ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON api_keys (organisation_id, user_id)")
    op.execute("CREATE INDEX ON api_keys (created_by)")
    op.execute("GRANT SELECT, INSERT, DELETE, UPDATE (last_used_at) ON api_keys TO chargeweave_app")
    op.execute("ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON api_keys
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Whoever has a key can find out whose it is.
    op.execute("""
        CREATE POLICY with_key ON api_keys
        USING (token_hash =
               decode(nullif(current_setting('chargeweave.api_key', true), ''), 'hex'))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE api_keys")
    op.execute("DELETE FROM users WHERE email IS NULL")
    op.execute("""
        ALTER TABLE users
            DROP CONSTRAINT users_password_check,
            ALTER COLUMN email SET NOT NULL,
            ALTER COLUMN password_hash SET NOT NULL
    """)
