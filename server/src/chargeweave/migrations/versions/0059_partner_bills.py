"""Partners are told of the sessions of their drivers, and get the bills."""

from alembic import op

revision = "0059"
down_revision = "0058"

FUNCTION = """
    CREATE OR REPLACE FUNCTION partners_to_tell()
    RETURNS TABLE (organisation_id uuid, partner_id uuid)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
    BEGIN ATOMIC
        SELECT partners.organisation_id, partners.id FROM public.partners
        WHERE state = 'connected' AND push_at <= now() AND ({wanted})
        ORDER BY push_at;
    END
"""


def _tell(*modules: str) -> None:
    wanted = " OR ".join(
        f"""endpoints @> '[{{"identifier": "{module}", "role": "RECEIVER"}}]'"""
        for module in modules
    )
    op.execute(FUNCTION.format(wanted=wanted))


def upgrade() -> None:
    op.execute("""
        ALTER TABLE roaming_objects
            ADD COLUMN partner_id uuid,
            ADD COLUMN session_id uuid,
            ADD COLUMN cost_id uuid,
            ADD FOREIGN KEY (organisation_id, partner_id)
                REFERENCES partners (organisation_id, id) ON DELETE CASCADE,
            DROP CONSTRAINT roaming_objects_kind_check,
            ADD CONSTRAINT roaming_objects_kind_check
                CHECK (kind IN ('location', 'evse', 'tariff', 'session', 'cdr')),
            ADD CONSTRAINT roaming_objects_partner_check
                CHECK ((kind IN ('session', 'cdr')) = (partner_id IS NOT NULL)),
            ADD CONSTRAINT roaming_objects_session_check
                CHECK ((kind = 'cdr') = (session_id IS NOT NULL))
    """)
    op.execute("""
        CREATE INDEX roaming_objects_partner_idx ON roaming_objects (organisation_id, partner_id)
        WHERE partner_id IS NOT NULL
    """)
    op.execute("""
        CREATE INDEX roaming_objects_session_idx ON roaming_objects (organisation_id, session_id)
        WHERE session_id IS NOT NULL
    """)
    op.execute("""
        CREATE INDEX roaming_objects_active_idx ON roaming_objects (organisation_id, id)
        WHERE kind = 'session' AND body->>'status' = 'ACTIVE'
    """)
    op.execute("""
        ALTER TABLE partner_permissions ADD COLUMN settled boolean NOT NULL DEFAULT false
    """)
    op.execute("""
        CREATE INDEX partner_permissions_open_idx ON partner_permissions (organisation_id, id)
        WHERE NOT settled
    """)
    _tell("locations", "tariffs", "sessions", "cdrs")


def downgrade() -> None:
    _tell("locations", "tariffs")
    op.execute("ALTER TABLE partner_permissions DROP COLUMN settled")
    op.execute("DROP INDEX roaming_objects_active_idx")
    op.execute("DELETE FROM roaming_objects WHERE kind IN ('session', 'cdr')")
    op.execute("""
        ALTER TABLE roaming_objects
            DROP COLUMN partner_id, DROP COLUMN session_id, DROP COLUMN cost_id,
            DROP CONSTRAINT roaming_objects_kind_check,
            ADD CONSTRAINT roaming_objects_kind_check
                CHECK (kind IN ('location', 'evse', 'tariff'))
    """)
