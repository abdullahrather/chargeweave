"""Photos on tickets, and steps of checklists that ask for one."""

from alembic import op

revision = "0048"
down_revision = "0047"


def upgrade() -> None:
    op.execute("ALTER TABLE ticket_steps ADD UNIQUE (organisation_id, id)")
    op.execute("""
        CREATE TABLE ticket_photos (
            organisation_id uuid NOT NULL,
            -- Made by whoever sends it, so that it can be sent again without being there twice.
            id uuid NOT NULL,
            ticket_id uuid NOT NULL,
            step_id uuid,
            at timestamptz NOT NULL DEFAULT now(),
            by_id uuid REFERENCES users ON DELETE SET NULL,
            width integer NOT NULL,
            height integer NOT NULL,
            image bytea NOT NULL,
            small bytea NOT NULL,
            PRIMARY KEY (organisation_id, id),
            FOREIGN KEY (organisation_id, ticket_id)
                REFERENCES tickets (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, step_id)
                REFERENCES ticket_steps (organisation_id, id) ON DELETE CASCADE
        )
    """)
    # They are compressed already.
    op.execute("ALTER TABLE ticket_photos ALTER image SET STORAGE EXTERNAL")
    op.execute("ALTER TABLE ticket_photos ALTER small SET STORAGE EXTERNAL")
    op.execute("CREATE INDEX ON ticket_photos (organisation_id, ticket_id)")
    op.execute("CREATE INDEX ON ticket_photos (organisation_id, step_id)")
    op.execute("CREATE INDEX ON ticket_photos (by_id)")
    op.execute("GRANT SELECT, INSERT, DELETE ON ticket_photos TO chargeweave_app")
    op.execute("ALTER TABLE ticket_photos ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON ticket_photos
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE ticket_photos")
    op.execute("ALTER TABLE ticket_steps DROP CONSTRAINT ticket_steps_organisation_id_id_key")
