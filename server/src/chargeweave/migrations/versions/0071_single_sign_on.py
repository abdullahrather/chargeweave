"""Single sign-on: people sign in where their organisation keeps its accounts."""

from alembic import op

revision = "0071"
down_revision = "0070"

_TABLES = ("organisation_domains", "identity_providers", "identities", "sso_sign_ins")


def upgrade() -> None:
    op.execute("ALTER TABLE organisations ADD COLUMN sso_required boolean NOT NULL DEFAULT false")
    op.execute("""
        CREATE TABLE organisation_domains (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            domain text NOT NULL,
            proof text NOT NULL,
            proven_at timestamptz,
            UNIQUE (organisation_id, domain)
        )
    """)
    # Many can say that a domain is theirs, but only one can have shown it.
    op.execute("""
        CREATE UNIQUE INDEX organisation_domains_proven_idx ON organisation_domains (domain)
        WHERE proven_at IS NOT NULL
    """)
    op.execute("""
        CREATE TABLE identity_providers (
            organisation_id uuid PRIMARY KEY REFERENCES organisations ON DELETE CASCADE,
            issuer text NOT NULL,
            client_id text NOT NULL,
            client_secret bytea NOT NULL,
            role text CHECK (role IN ('operator', 'technician', 'viewer', 'own')),
            own_role_id uuid,
            worked_at timestamptz,
            FOREIGN KEY (organisation_id, own_role_id) REFERENCES own_roles (organisation_id, id),
            CONSTRAINT identity_providers_own_role_check
                CHECK ((role IS NOT DISTINCT FROM 'own') = (own_role_id IS NOT NULL))
        )
    """)
    op.execute("CREATE INDEX ON identity_providers (organisation_id, own_role_id)")
    # Whoever is no member any more is somebody new when they come back.
    op.execute("""
        CREATE TABLE identities (
            organisation_id uuid NOT NULL,
            subject text NOT NULL,
            user_id uuid NOT NULL,
            PRIMARY KEY (organisation_id, subject),
            UNIQUE (organisation_id, user_id),
            FOREIGN KEY (organisation_id, user_id) REFERENCES memberships ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE sso_sign_ins (
            state_hash bytea PRIMARY KEY,
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            browser_hash bytea NOT NULL,
            nonce text NOT NULL,
            verifier text NOT NULL,
            locale text NOT NULL CHECK (locale IN ('en', 'de')),
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX ON sso_sign_ins (organisation_id)")
    op.execute("""
        GRANT SELECT, INSERT, DELETE, UPDATE (proven_at) ON organisation_domains TO chargeweave_app
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON identity_providers TO chargeweave_app")
    op.execute("GRANT SELECT, INSERT, DELETE ON identities, sso_sign_ins TO chargeweave_app")
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)

    # Such a session is over when the person is no member any more.
    op.execute("""
        ALTER TABLE sessions
            ADD COLUMN sso_organisation_id uuid,
            ADD FOREIGN KEY (sso_organisation_id, user_id) REFERENCES memberships ON DELETE CASCADE
    """)
    op.execute("CREATE INDEX ON sessions (sso_organisation_id, user_id)")

    # Before anybody is signed in, nobody knows yet which organisation it is about.
    op.execute("""
        CREATE FUNCTION find_sso(of_domain text) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id FROM public.organisation_domains
            JOIN public.identity_providers USING (organisation_id)
            WHERE domain = of_domain AND proven_at IS NOT NULL;
        END
    """)
    op.execute("""
        CREATE FUNCTION delete_expired_sso_sign_ins() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            DELETE FROM public.sso_sign_ins WHERE expires_at <= now();
        END
    """)
    for function in ("find_sso", "delete_expired_sso_sign_ins"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_sso, delete_expired_sso_sign_ins")
    # They were only good for an organisation that wants them.
    op.execute("DELETE FROM sessions WHERE sso_organisation_id IS NOT NULL")
    op.execute("ALTER TABLE sessions DROP COLUMN sso_organisation_id")
    op.execute("DROP TABLE sso_sign_ins, identities, identity_providers, organisation_domains")
    op.execute("ALTER TABLE organisations DROP COLUMN sso_required")
