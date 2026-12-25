"""SCIM: an organisation's identity provider says who its members are."""

from alembic import op

revision = "0073"
down_revision = "0072"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE scim_tokens (
            organisation_id uuid PRIMARY KEY REFERENCES organisations ON DELETE CASCADE,
            token_hash bytea NOT NULL UNIQUE,
            begins text NOT NULL,
            created_by uuid REFERENCES users ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            last_used_at timestamptz
        )
    """)
    op.execute("CREATE INDEX ON scim_tokens (created_by)")
    # Not bound to a membership, which comes and goes with `active`.
    op.execute("""
        CREATE TABLE scim_users (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES scim_tokens ON DELETE CASCADE,
            user_id uuid REFERENCES users ON DELETE CASCADE,
            user_name text NOT NULL,
            external_id text,
            resource jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            changed_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, user_id)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX scim_users_user_name_idx
        ON scim_users (organisation_id, lower(user_name))
    """)
    op.execute("CREATE INDEX ON scim_users (organisation_id, external_id)")
    op.execute("CREATE INDEX ON scim_users (user_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON scim_tokens, scim_users TO chargeweave_app")
    for table in ("scim_tokens", "scim_users"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    # Only the token says which organisation a request is about.
    op.execute("""
        CREATE FUNCTION find_scim(by_token_hash bytea) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id FROM public.scim_tokens WHERE token_hash = by_token_hash;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION find_scim FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_scim TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_scim")
    op.execute("DROP TABLE scim_users, scim_tokens")
