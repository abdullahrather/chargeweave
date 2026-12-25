"""Cars that give something back when the site needs it."""

from alembic import op

revision = "0076"
down_revision = "0075"

REASONS = """
    ALTER TABLE power_reasons DROP CONSTRAINT power_reasons_reason_check,
        ADD CONSTRAINT power_reasons_reason_check CHECK (reason IN
            ('station', 'car', 'price', 'circuit', 'turn', 'uncontrolled', 'free'{more}))
"""


def upgrade() -> None:
    op.execute("""
        ALTER TABLE vehicles ADD COLUMN keeps_percent integer,
            ADD CONSTRAINT vehicles_keeps_percent_check
                CHECK (keeps_percent IS NULL
                    OR (keeps_percent BETWEEN 10 AND 90 AND battery_kwh IS NOT NULL))
    """)
    op.execute("ALTER TABLE charging_sessions ADD COLUMN can_return_w numeric(10, 1)")
    op.execute("ALTER TABLE charging_plans ADD COLUMN returns integer NOT NULL DEFAULT 0")
    op.execute(REASONS.format(more=", 'gives'"))
    op.execute("""
        CREATE TABLE return_orders (
            session_id uuid PRIMARY KEY,
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            amps integer NOT NULL CHECK (amps >= 0),
            watts integer NOT NULL CHECK (watts >= 0),
            until timestamptz NOT NULL,
            asked_at timestamptz NOT NULL,
            -- When it answered. Until then it may give what it was asked for before.
            told_at timestamptz,
            before_amps integer NOT NULL DEFAULT 0,
            refusal text,
            FOREIGN KEY (organisation_id, session_id)
                REFERENCES charging_sessions (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON return_orders (organisation_id, session_id)")
    op.execute("CREATE INDEX ON return_orders (station_id) WHERE told_at IS NULL")
    op.execute("GRANT SELECT, INSERT, UPDATE ON return_orders TO chargeweave_app")
    op.execute("ALTER TABLE return_orders ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON return_orders
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE return_orders")
    op.execute("DELETE FROM power_reasons WHERE reason = 'gives'")
    op.execute(REASONS.format(more=""))
    op.execute("ALTER TABLE charging_plans DROP COLUMN returns")
    op.execute("ALTER TABLE charging_sessions DROP COLUMN can_return_w")
    op.execute("ALTER TABLE vehicles DROP COLUMN keeps_percent")
