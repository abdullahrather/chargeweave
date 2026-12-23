"""Charging sessions, as the stations report them."""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE charging_sessions (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            transaction_id text NOT NULL,
            number integer,
            evse integer,
            connector integer,
            started_at timestamptz NOT NULL,
            ended_at timestamptz,
            stop_reason text,
            meter_start_wh numeric(14, 3),
            meter_wh numeric(14, 3),
            power_w numeric(10, 1),
            soc numeric(4, 1),
            measured_at timestamptz,
            UNIQUE (station_id, transaction_id),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON charging_sessions (organisation_id, id)")
    op.execute("CREATE INDEX ON charging_sessions (organisation_id, station_id, id)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON charging_sessions TO chargeweave_app")
    op.execute("ALTER TABLE charging_sessions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON charging_sessions
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE charging_sessions")
