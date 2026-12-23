"""Every meter reading, and what else makes a session independent of the order of its news."""

from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE charging_sessions
            ADD COLUMN start_reported boolean NOT NULL DEFAULT false,
            ADD COLUMN begin_wh numeric(14, 3),
            ADD COLUMN end_wh numeric(14, 3),
            ADD COLUMN received int4multirange NOT NULL DEFAULT '{}',
            ADD COLUMN abandoned boolean NOT NULL DEFAULT false
    """)
    op.execute("""
        UPDATE charging_sessions SET
            start_reported = true,
            begin_wh = meter_start_wh,
            end_wh = CASE WHEN ended_at IS NOT NULL THEN meter_wh END
    """)
    op.execute("DROP INDEX charging_sessions_organisation_id_id_idx")
    op.execute("""
        CREATE INDEX charging_sessions_not_ended_idx ON charging_sessions (station_id, evse)
        WHERE ended_at IS NULL
    """)
    op.execute("ALTER TABLE charging_sessions ADD UNIQUE (organisation_id, id)")
    op.execute("""
        CREATE TABLE meter_readings (
            organisation_id uuid NOT NULL,
            session_id uuid NOT NULL,
            at timestamptz NOT NULL,
            energy_wh numeric(14, 3),
            power_w numeric(10, 1),
            soc numeric(4, 1),
            PRIMARY KEY (session_id, at),
            FOREIGN KEY (organisation_id, session_id)
                REFERENCES charging_sessions (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        INSERT INTO meter_readings
        SELECT organisation_id, id, measured_at, meter_wh, power_w, soc
        FROM charging_sessions WHERE measured_at IS NOT NULL
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON meter_readings TO chargeweave_app")
    op.execute("ALTER TABLE meter_readings ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON meter_readings
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE meter_readings")
    op.execute("DROP INDEX charging_sessions_not_ended_idx")
    op.execute(
        "ALTER TABLE charging_sessions DROP CONSTRAINT charging_sessions_organisation_id_id_key"
    )
    op.execute("CREATE INDEX ON charging_sessions (organisation_id, id)")
    op.execute("""
        ALTER TABLE charging_sessions
            DROP COLUMN start_reported, DROP COLUMN begin_wh, DROP COLUMN end_wh,
            DROP COLUMN received, DROP COLUMN abandoned
    """)
