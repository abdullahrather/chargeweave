"""The cards and apps of partners' drivers."""

from alembic import op

revision = "0057"
down_revision = "0056"


def upgrade() -> None:
    op.execute("ALTER TABLE partners ADD COLUMN tokens_at timestamptz NOT NULL DEFAULT now()")
    op.execute("""
        CREATE TABLE partner_tokens (
            organisation_id uuid NOT NULL,
            partner_id uuid NOT NULL,
            country_code text NOT NULL,
            party_id text NOT NULL,
            type text NOT NULL,
            uid text NOT NULL,
            valid boolean NOT NULL,
            whitelist text NOT NULL,
            body jsonb NOT NULL,
            changed_at timestamptz NOT NULL,
            received_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (organisation_id, partner_id, country_code, party_id, type, uid),
            FOREIGN KEY (organisation_id, partner_id) REFERENCES partners (organisation_id, id)
                ON DELETE CASCADE,
            CONSTRAINT partner_tokens_type_check
                CHECK (type IN ('AD_HOC_USER', 'APP_USER', 'OTHER', 'RFID')),
            CONSTRAINT partner_tokens_whitelist_check
                CHECK (whitelist IN ('ALWAYS', 'ALLOWED', 'ALLOWED_OFFLINE', 'NEVER'))
        )
    """)
    op.execute("CREATE INDEX partner_tokens_uid_idx ON partner_tokens (organisation_id, uid)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON partner_tokens TO chargeweave_app")
    op.execute("ALTER TABLE partner_tokens ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partner_tokens
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        CREATE FUNCTION partners_to_ask_for_tokens()
        RETURNS TABLE (organisation_id uuid, partner_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT partners.organisation_id, partners.id FROM public.partners
            WHERE state = 'connected' AND tokens_at <= now()
                AND endpoints @> '[{"identifier": "tokens", "role": "SENDER"}]'
            ORDER BY tokens_at;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION partners_to_ask_for_tokens FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION partners_to_ask_for_tokens TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION partners_to_ask_for_tokens")
    op.execute("DROP TABLE partner_tokens")
    op.execute("ALTER TABLE partners DROP COLUMN tokens_at")
