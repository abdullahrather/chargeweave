"""Partners tell our stations what to do for their drivers."""

from alembic import op

revision = "0060"
down_revision = "0059"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE partner_permissions
            ADD COLUMN command_id uuid UNIQUE REFERENCES station_commands ON DELETE SET NULL,
            DROP CONSTRAINT partner_permissions_method_check,
            ADD CONSTRAINT partner_permissions_method_check
                CHECK (method IN ('AUTH_REQUEST', 'COMMAND', 'WHITELIST'))
    """)
    op.execute("""
        CREATE TABLE partner_commands (
            id uuid PRIMARY KEY REFERENCES station_commands ON DELETE CASCADE,
            organisation_id uuid NOT NULL,
            partner_id uuid NOT NULL,
            country_code text NOT NULL,
            party_id text NOT NULL,
            response_url text NOT NULL,
            answer_at timestamptz NOT NULL DEFAULT now(),
            failures integer NOT NULL DEFAULT 0,
            answered boolean NOT NULL DEFAULT false,
            FOREIGN KEY (organisation_id, partner_id) REFERENCES partners (organisation_id, id)
                ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX partner_commands_partner_idx ON partner_commands (organisation_id, partner_id)
    """)
    op.execute("""
        CREATE INDEX partner_commands_open_idx ON partner_commands (answer_at) WHERE NOT answered
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON partner_commands TO chargeweave_app")
    op.execute("ALTER TABLE partner_commands ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partner_commands
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Those that the station has dealt with, or never will: see commands.LIMITS.
    op.execute("""
        CREATE FUNCTION partner_commands_to_answer()
        RETURNS TABLE (organisation_id uuid, command_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT asked.organisation_id, asked.id FROM public.partner_commands AS asked
            JOIN public.station_commands AS told ON told.id = asked.id
            WHERE NOT answered AND answer_at <= now() AND (
                told.status NOT IN ('waiting', 'sent')
                OR told.status = 'waiting' AND told.created_at < now() - interval '30 seconds'
                OR told.created_at < now() - interval '65 seconds'
            )
            ORDER BY answer_at LIMIT 100;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION partner_commands_to_answer FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION partner_commands_to_answer TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION partner_commands_to_answer")
    op.execute("DROP TABLE partner_commands")
    op.execute("DELETE FROM partner_permissions WHERE method = 'COMMAND'")
    op.execute("""
        ALTER TABLE partner_permissions
            DROP COLUMN command_id,
            DROP CONSTRAINT partner_permissions_method_check,
            ADD CONSTRAINT partner_permissions_method_check
                CHECK (method IN ('AUTH_REQUEST', 'WHITELIST'))
    """)
