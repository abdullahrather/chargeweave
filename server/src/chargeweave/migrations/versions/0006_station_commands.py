"""What people tell stations to do."""

from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE station_commands (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            command jsonb NOT NULL,
            status text NOT NULL DEFAULT 'waiting',
            answer text,
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON station_commands (organisation_id, station_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON station_commands TO chargeweave_app")
    op.execute("ALTER TABLE station_commands ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON station_commands
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE station_commands")
