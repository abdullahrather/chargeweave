"""Partners are told what changed."""

from alembic import op

revision = "0056"
down_revision = "0055"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE partners
            ADD COLUMN pushed_until timestamptz,
            ADD COLUMN push_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN push_failures integer NOT NULL DEFAULT 0
    """)
    # Those that want to be told, in all organisations. The server enters each one after that.
    op.execute("""
        CREATE FUNCTION partners_to_tell()
        RETURNS TABLE (organisation_id uuid, partner_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT partners.organisation_id, partners.id FROM public.partners
            WHERE state = 'connected' AND push_at <= now() AND (
                endpoints @> '[{"identifier": "locations", "role": "RECEIVER"}]'
                OR endpoints @> '[{"identifier": "tariffs", "role": "RECEIVER"}]'
            )
            ORDER BY push_at;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION partners_to_tell FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION partners_to_tell TO chargeweave_app")
    op.execute("""
        CREATE INDEX roaming_objects_updated_idx ON roaming_objects (organisation_id, updated_at)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX roaming_objects_updated_idx")
    op.execute("DROP FUNCTION partners_to_tell")
    op.execute("""
        ALTER TABLE partners
            DROP COLUMN pushed_until, DROP COLUMN push_at, DROP COLUMN push_failures
    """)
