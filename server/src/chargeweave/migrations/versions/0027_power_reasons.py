"""Why each car gets the power that it gets."""

from alembic import op

revision = "0027"
down_revision = "0026"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE power_reasons (
            session_id uuid,
            at timestamptz,
            organisation_id uuid NOT NULL,
            reason text NOT NULL CHECK (reason IN
                ('station', 'car', 'price', 'circuit', 'turn', 'uncontrolled', 'free')),
            amps integer CHECK (amps >= 0),
            phases integer NOT NULL CHECK (phases BETWEEN 1 AND 3),
            circuit text,
            cars integer NOT NULL CHECK (cars >= 0),
            others integer NOT NULL,
            PRIMARY KEY (session_id, at),
            FOREIGN KEY (organisation_id, session_id)
                REFERENCES charging_sessions (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON power_reasons TO chargeweave_app")
    op.execute("ALTER TABLE power_reasons ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON power_reasons
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE power_reasons")
