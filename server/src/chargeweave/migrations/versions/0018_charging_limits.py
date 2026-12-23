"""What each charging point may take from the grid."""

from alembic import op

revision = "0018"
down_revision = "0017"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE charging_limits (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            station_id uuid NOT NULL,
            evse integer NOT NULL CHECK (evse > 0),
            -- What it may take now, and what it may once that has run out.
            kind text NOT NULL CHECK (kind IN ('now', 'fallback')),
            -- What the station has agreed to.
            amps integer CHECK (amps >= 0),
            until timestamptz,
            -- What it is asked for and hasn't answered yet. No amps: to forget the limit.
            asked_at timestamptz,
            asked_amps integer CHECK (asked_amps >= 0),
            asked_until timestamptz,
            -- The most it was asked for before that without an answer. It may have heard it.
            doubt_amps integer,
            doubt_until timestamptz,
            -- Why it didn't agree to the last limit it answered.
            refusal text,
            PRIMARY KEY (station_id, evse, kind),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE,
            CHECK (kind = 'now' OR num_nonnulls(until, asked_until, doubt_until) = 0),
            CHECK (kind = 'fallback' OR num_nonnulls(amps, until) IN (0, 2)),
            CHECK (kind = 'fallback' OR num_nonnulls(asked_amps, asked_until) IN (0, 2))
        )
    """)
    op.execute("CREATE INDEX ON charging_limits (organisation_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON charging_limits TO chargeweave_app")
    op.execute("ALTER TABLE charging_limits ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON charging_limits
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE charging_limits")
