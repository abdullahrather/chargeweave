"""Roaming partners."""

from alembic import op

revision = "0054"
down_revision = "0053"


def upgrade() -> None:
    # Who the organisation is to partners. The same party can't be two organisations.
    op.execute("""
        ALTER TABLE organisations
            ADD COLUMN roaming_country text,
            ADD COLUMN roaming_party text,
            ADD CONSTRAINT organisations_roaming_check CHECK (
                (roaming_country IS NULL) = (roaming_party IS NULL)
                AND roaming_country ~ '^[A-Z]{2}$' AND roaming_party ~ '^[A-Z0-9]{3}$'
            ),
            ADD CONSTRAINT organisations_roaming_key UNIQUE (roaming_country, roaming_party)
    """)
    op.execute("""
        CREATE TABLE partners (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            state text NOT NULL,
            token_hash bytea UNIQUE,
            their_token bytea,
            versions_url text,
            version text,
            endpoints jsonb NOT NULL DEFAULT '[]',
            roles jsonb NOT NULL DEFAULT '[]',
            created_at timestamptz NOT NULL DEFAULT now(),
            connected_at timestamptz,
            UNIQUE (organisation_id, id),
            CONSTRAINT partners_state_check
                CHECK (state IN ('invited', 'connecting', 'connected', 'ended')),
            CONSTRAINT partners_connected_check CHECK (
                state <> 'connected' OR (token_hash IS NOT NULL AND their_token IS NOT NULL
                    AND versions_url IS NOT NULL AND version IS NOT NULL)
            ),
            CONSTRAINT partners_ended_check
                CHECK (state <> 'ended' OR (token_hash IS NULL AND their_token IS NULL))
        )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON partners TO chargeweave_app")
    op.execute("ALTER TABLE partners ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partners
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Whoever knows the token is the partner, in whatever organisation.
    op.execute("""
        CREATE FUNCTION find_partner(token bytea)
        RETURNS TABLE (organisation_id uuid, partner_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT partners.organisation_id, partners.id FROM public.partners
            WHERE token_hash = token;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION find_partner FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_partner TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_partner")
    op.execute("DROP TABLE partners")
    op.execute("ALTER TABLE organisations DROP COLUMN roaming_country, DROP COLUMN roaming_party")
