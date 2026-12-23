"""One command for many stations, a few at a time."""

from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE bulk_commands (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            command jsonb NOT NULL,
            asked_by uuid REFERENCES users ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            stopped_at timestamptz,
            finished_at timestamptz,
            UNIQUE (organisation_id, id)
        )
    """)
    op.execute("CREATE INDEX ON bulk_commands (asked_by)")
    op.execute("""
        CREATE INDEX bulk_commands_unfinished_idx ON bulk_commands (id) WHERE finished_at IS NULL
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON bulk_commands TO chargeweave_app")
    op.execute("ALTER TABLE bulk_commands ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON bulk_commands
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        ALTER TABLE station_commands
            ADD COLUMN bulk_id uuid,
            ADD FOREIGN KEY (organisation_id, bulk_id)
                REFERENCES bulk_commands (organisation_id, id) ON DELETE CASCADE
    """)
    op.execute("""
        CREATE INDEX station_commands_bulk_id_idx ON station_commands (bulk_id, status)
        WHERE bulk_id IS NOT NULL
    """)
    op.execute("""
        CREATE FUNCTION unfinished_bulk_commands() RETURNS TABLE (organisation_id uuid, id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id, id FROM public.bulk_commands WHERE finished_at IS NULL
            ORDER BY id;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION unfinished_bulk_commands FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION unfinished_bulk_commands TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION unfinished_bulk_commands")
    op.execute("DELETE FROM station_commands WHERE bulk_id IS NOT NULL")
    op.execute("ALTER TABLE station_commands DROP COLUMN bulk_id")
    op.execute("DROP TABLE bulk_commands")
