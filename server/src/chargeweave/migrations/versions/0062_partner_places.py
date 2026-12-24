"""Where our drivers can charge at partners, and what it costs there."""

from alembic import op

revision = "0062"
down_revision = "0061"

OLD = """
    CREATE FUNCTION partners_to_ask_for_tokens()
    RETURNS TABLE (organisation_id uuid, partner_id uuid)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
    BEGIN ATOMIC
        SELECT partners.organisation_id, partners.id FROM public.partners
        WHERE state = 'connected' AND tokens_at <= now()
            AND endpoints @> '[{"identifier": "tokens", "role": "SENDER"}]'
        ORDER BY tokens_at;
    END
"""


def upgrade() -> None:
    op.execute("""
        ALTER TABLE partners
            ADD COLUMN locations_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN tariffs_at timestamptz NOT NULL DEFAULT now()
    """)
    op.execute("""
        CREATE TABLE partner_objects (
            organisation_id uuid NOT NULL,
            partner_id uuid NOT NULL,
            kind text NOT NULL,
            country_code text NOT NULL,
            party_id text NOT NULL,
            id text NOT NULL,
            body jsonb NOT NULL,
            changed_at timestamptz NOT NULL,
            received_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (organisation_id, partner_id, kind, country_code, party_id, id),
            FOREIGN KEY (organisation_id, partner_id) REFERENCES partners (organisation_id, id)
                ON DELETE CASCADE,
            CONSTRAINT partner_objects_kind_check CHECK (kind IN ('location', 'tariff'))
        )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON partner_objects TO chargeweave_app")
    op.execute("ALTER TABLE partner_objects ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partner_objects
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("DROP FUNCTION partners_to_ask_for_tokens")
    op.execute("""
        CREATE FUNCTION partners_to_ask()
        RETURNS TABLE (organisation_id uuid, partner_id uuid, module text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT partners.organisation_id, partners.id, due.module
            FROM public.partners CROSS JOIN LATERAL (VALUES
                ('tariffs', tariffs_at), ('locations', locations_at), ('tokens', tokens_at)
            ) AS due (module, at)
            WHERE state = 'connected' AND due.at <= now() AND endpoints @> jsonb_build_array(
                jsonb_build_object('identifier', due.module, 'role', 'SENDER')
            )
            ORDER BY due.at;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION partners_to_ask FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION partners_to_ask TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION partners_to_ask")
    op.execute(OLD)
    op.execute("REVOKE EXECUTE ON FUNCTION partners_to_ask_for_tokens FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION partners_to_ask_for_tokens TO chargeweave_app")
    op.execute("DROP TABLE partner_objects")
    op.execute("ALTER TABLE partners DROP COLUMN locations_at, DROP COLUMN tariffs_at")
