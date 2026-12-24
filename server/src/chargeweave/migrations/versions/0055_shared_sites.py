"""What roaming partners are shown."""

from alembic import op

revision = "0055"
down_revision = "0054"


def upgrade() -> None:
    op.execute("ALTER TABLE sites ADD COLUMN roaming_address jsonb")
    op.execute("""
        CREATE TABLE roaming_objects (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            kind text NOT NULL,
            id uuid NOT NULL,
            location_id uuid,
            body jsonb NOT NULL,
            removed boolean NOT NULL DEFAULT false,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (organisation_id, kind, id),
            CONSTRAINT roaming_objects_kind_check CHECK (kind IN ('location', 'evse', 'tariff')),
            CONSTRAINT roaming_objects_location_check
                CHECK ((kind = 'evse') = (location_id IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE INDEX roaming_objects_location_idx ON roaming_objects (organisation_id, location_id)
        WHERE location_id IS NOT NULL
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON roaming_objects TO chargeweave_app")
    op.execute("ALTER TABLE roaming_objects ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON roaming_objects
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE roaming_objects")
    op.execute("ALTER TABLE sites DROP COLUMN roaming_address")
