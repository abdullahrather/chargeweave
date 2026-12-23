"""Circuits of a site, and what hangs on them."""

from alembic import op

revision = "0017"
down_revision = "0016"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE circuits (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            site_id uuid NOT NULL,
            parent_id uuid,
            name text NOT NULL,
            amps integer NOT NULL CHECK (amps > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            -- What refers to a circuit is at the same site.
            UNIQUE (organisation_id, site_id, id),
            FOREIGN KEY (organisation_id, site_id)
                REFERENCES sites (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, site_id, parent_id)
                REFERENCES circuits (organisation_id, site_id, id),
            CHECK (parent_id <> id)
        )
    """)
    op.execute("CREATE INDEX ON circuits (organisation_id, site_id, parent_id)")
    # Without the site and the parent, so that no circuit ends up below itself.
    op.execute("GRANT SELECT, INSERT, DELETE, UPDATE (name, amps) ON circuits TO chargeweave_app")
    op.execute("ALTER TABLE circuits ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON circuits
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        ALTER TABLE stations
            ADD COLUMN circuit_id uuid,
            ADD COLUMN amps integer CHECK (amps > 0),
            ADD COLUMN phases text CHECK (phases IN
                ('L1L2L3', 'L2L3L1', 'L3L1L2', 'L1L3L2', 'L2L1L3', 'L3L2L1', 'L1', 'L2', 'L3')),
            ADD CHECK (num_nonnulls(circuit_id, amps, phases) IN (0, 3)),
            ADD FOREIGN KEY (organisation_id, site_id, circuit_id)
                REFERENCES circuits (organisation_id, site_id, id)
    """)
    op.execute("""
        CREATE INDEX stations_circuit_id_idx ON stations (organisation_id, site_id, circuit_id)
        WHERE circuit_id IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE stations DROP COLUMN circuit_id, DROP COLUMN amps, DROP COLUMN phases")
    op.execute("DROP TABLE circuits")
