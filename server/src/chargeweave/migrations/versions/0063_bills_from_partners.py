"""What our drivers did at partners' stations, and the bills for it."""

from alembic import op

revision = "0063"
down_revision = "0062"

TO_ASK = """
    CREATE OR REPLACE FUNCTION partners_to_ask()
    RETURNS TABLE (organisation_id uuid, partner_id uuid, module text)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
    BEGIN ATOMIC
        SELECT partners.organisation_id, partners.id, due.module
        FROM public.partners CROSS JOIN LATERAL (VALUES
            ('tariffs', tariffs_at), ('locations', locations_at), ('tokens', tokens_at) {more}
        ) AS due (module, at)
        WHERE state = 'connected' AND due.at <= now() AND endpoints @> jsonb_build_array(
            jsonb_build_object('identifier', due.module, 'role', 'SENDER')
        )
        ORDER BY due.at;
    END
"""


def upgrade() -> None:
    op.execute("""
        ALTER TABLE partners
            ADD COLUMN sessions_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN sessions_until timestamptz,
            ADD COLUMN cdrs_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN cdrs_until timestamptz
    """)
    op.execute(TO_ASK.format(more=", ('sessions', sessions_at), ('cdrs', cdrs_at)"))
    op.execute("""
        ALTER TABLE partner_objects
            DROP CONSTRAINT partner_objects_kind_check,
            ADD CONSTRAINT partner_objects_kind_check
                CHECK (kind IN ('location', 'tariff', 'session'))
    """)
    op.execute("""
        CREATE TABLE partner_bills (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            partner_id uuid,
            partner text NOT NULL,
            country_code text NOT NULL,
            party_id text NOT NULL,
            number text NOT NULL,
            session_id text,
            credits text,
            began_at timestamptz NOT NULL,
            ended_at timestamptz NOT NULL,
            card_id uuid,
            vehicle_id uuid,
            kwh numeric NOT NULL,
            currency text NOT NULL,
            net numeric NOT NULL,
            gross numeric,
            problems text[] NOT NULL,
            expected_net numeric,
            unchecked text,
            body jsonb NOT NULL,
            received_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, country_code, party_id, number),
            FOREIGN KEY (organisation_id, partner_id) REFERENCES partners (organisation_id, id)
                ON DELETE SET NULL (partner_id),
            FOREIGN KEY (organisation_id, card_id) REFERENCES cards (organisation_id, id)
                ON DELETE SET NULL (card_id),
            FOREIGN KEY (organisation_id, vehicle_id) REFERENCES vehicles (organisation_id, id)
                ON DELETE SET NULL (vehicle_id)
        )
    """)
    for name, columns in (
        ("began", "organisation_id, began_at DESC, id"),
        ("partner", "organisation_id, partner_id"),
        ("card", "organisation_id, card_id"),
        ("vehicle", "organisation_id, vehicle_id"),
        ("session", "organisation_id, country_code, party_id, session_id"),
    ):
        op.execute(f"CREATE INDEX partner_bills_{name}_idx ON partner_bills ({columns})")
    # A bill is never changed by the server. The references may be emptied, which the database does.
    op.execute("GRANT SELECT, INSERT ON partner_bills TO chargeweave_app")
    op.execute("ALTER TABLE partner_bills ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partner_bills
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE partner_bills")
    op.execute("DELETE FROM partner_objects WHERE kind = 'session'")
    op.execute("""
        ALTER TABLE partner_objects
            DROP CONSTRAINT partner_objects_kind_check,
            ADD CONSTRAINT partner_objects_kind_check CHECK (kind IN ('location', 'tariff'))
    """)
    op.execute(TO_ASK.format(more=""))
    op.execute("""
        ALTER TABLE partners
            DROP COLUMN sessions_at, DROP COLUMN sessions_until,
            DROP COLUMN cdrs_at, DROP COLUMN cdrs_until
    """)
