"""What else takes power from a circuit, and the meter that measures it."""

from alembic import op

revision = "0020"
down_revision = "0019"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE circuits
            -- The most that everything but charging stations takes from each phase.
            ADD COLUMN building_amps integer CHECK (building_amps > 0),
            ADD COLUMN meter_key_hash bytea,
            ADD CHECK (meter_key_hash IS NULL OR building_amps IS NOT NULL)
    """)
    op.execute("GRANT UPDATE (building_amps, meter_key_hash) ON circuits TO chargeweave_app")
    op.execute("""
        CREATE TABLE building_readings (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            circuit_id uuid NOT NULL REFERENCES circuits ON DELETE CASCADE,
            at timestamptz NOT NULL DEFAULT now(),
            amps numeric(7, 1)[] NOT NULL CHECK (cardinality(amps) = 3),
            PRIMARY KEY (circuit_id, at)
        )
    """)
    op.execute("CREATE INDEX ON building_readings (organisation_id)")
    op.execute("GRANT SELECT, INSERT, DELETE ON building_readings TO chargeweave_app")
    op.execute("ALTER TABLE building_readings ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON building_readings
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE building_readings")
    op.execute("ALTER TABLE circuits DROP COLUMN meter_key_hash, DROP COLUMN building_amps")
