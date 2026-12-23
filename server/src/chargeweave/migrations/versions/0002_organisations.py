"""Organisations, members, invitations and the audit log, kept apart by row-level security."""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    # Who is asking, and for which organisation. The server sets both for each transaction; when
    # they aren't set, these are null and the policies below let nothing through.
    op.execute("""
        CREATE FUNCTION asking_user() RETURNS uuid LANGUAGE sql STABLE
        RETURN nullif(current_setting('chargeweave.user_id', true), '')::uuid
    """)
    op.execute("""
        CREATE FUNCTION asking_organisation() RETURNS uuid LANGUAGE sql STABLE
        RETURN nullif(current_setting('chargeweave.organisation_id', true), '')::uuid
    """)

    op.execute("""
        CREATE TABLE organisations (
            id uuid PRIMARY KEY,
            name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE memberships (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
            role text NOT NULL CHECK (role IN ('owner', 'operator', 'viewer')),
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (organisation_id, user_id)
        )
    """)
    op.execute("CREATE INDEX ON memberships (user_id)")
    op.execute("""
        CREATE TABLE invitations (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            email text NOT NULL,
            role text NOT NULL CHECK (role IN ('owner', 'operator', 'viewer')),
            token_hash bytea NOT NULL UNIQUE,
            expires_at timestamptz NOT NULL,
            UNIQUE (organisation_id, email)
        )
    """)
    op.execute("""
        CREATE TABLE audit_log (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            actor_id uuid REFERENCES users ON DELETE SET NULL,
            action text NOT NULL,
            details jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ON audit_log (organisation_id, id)")
    op.execute("CREATE INDEX ON audit_log (actor_id)")

    op.execute("GRANT SELECT, INSERT, UPDATE ON organisations TO chargeweave_app")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON memberships, invitations TO chargeweave_app"
    )
    # What is in the audit log stays there: the server can add to it, not change it.
    op.execute("GRANT SELECT, INSERT ON audit_log TO chargeweave_app")

    for table in ("organisations", "memberships", "invitations", "audit_log"):
        column = "id" if table == "organisations" else "organisation_id"
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING ({column} = (SELECT asking_organisation()))
        """)

    # People also see which organisations they are in, before they choose one.
    op.execute("""
        CREATE POLICY own_memberships ON memberships FOR SELECT
        USING (user_id = (SELECT asking_user()))
    """)
    op.execute("""
        CREATE POLICY own_organisations ON organisations FOR SELECT
        USING (id IN (SELECT organisation_id FROM memberships
                      WHERE user_id = (SELECT asking_user())))
    """)
    # Whoever has the link of an invitation can read that invitation.
    op.execute("""
        CREATE POLICY with_link ON invitations FOR SELECT
        USING (token_hash =
               decode(nullif(current_setting('chargeweave.invitation', true), ''), 'hex'))
    """)

    # Cleaning up works across organisations, so it gets a way to do only that.
    op.execute("""
        CREATE FUNCTION delete_expired_invitations() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            DELETE FROM public.invitations WHERE expires_at <= now();
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION delete_expired_invitations FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION delete_expired_invitations TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION delete_expired_invitations")
    op.execute("DROP TABLE audit_log, invitations, memberships, organisations")
    op.execute("DROP FUNCTION asking_user, asking_organisation")
