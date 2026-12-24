"""Tickets: work at a station or a site, who does it, and everything that happened to it."""

from alembic import op

revision = "0045"
down_revision = "0044"


def upgrade() -> None:
    # So that tickets can only point to alarms of their own organisation.
    op.execute("ALTER TABLE alarms ADD UNIQUE (organisation_id, id)")
    op.execute("DROP INDEX alarms_organisation_id_id_idx")
    op.execute("""
        CREATE TABLE tickets (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            number integer NOT NULL,
            title text NOT NULL,
            description text,
            kind text NOT NULL,
            priority text NOT NULL,
            state text NOT NULL DEFAULT 'open',
            site_id uuid NOT NULL,
            station_id uuid,
            alarm_id uuid,
            due_on date,
            assigned_to uuid,
            created_at timestamptz NOT NULL DEFAULT now(),
            changed_at timestamptz NOT NULL DEFAULT now(),
            done_at timestamptz,
            UNIQUE (organisation_id, id),
            UNIQUE (organisation_id, number),
            -- An alarm has one ticket at most.
            UNIQUE (organisation_id, alarm_id),
            CONSTRAINT tickets_done_check CHECK ((state = 'done') = (done_at IS NOT NULL)),
            FOREIGN KEY (organisation_id, site_id)
                REFERENCES sites (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE SET NULL (station_id),
            FOREIGN KEY (organisation_id, alarm_id)
                REFERENCES alarms (organisation_id, id) ON DELETE SET NULL (alarm_id),
            -- Who leaves the organisation has no tickets there any more.
            FOREIGN KEY (organisation_id, assigned_to)
                REFERENCES memberships (organisation_id, user_id) ON DELETE SET NULL (assigned_to)
        )
    """)
    op.execute("CREATE INDEX ON tickets (organisation_id, site_id)")
    op.execute("CREATE INDEX ON tickets (organisation_id, station_id)")
    op.execute("CREATE INDEX ON tickets (organisation_id, assigned_to)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON tickets TO chargeweave_app")
    op.execute("ALTER TABLE tickets ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON tickets
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        CREATE TABLE ticket_entries (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            ticket_id uuid NOT NULL,
            at timestamptz NOT NULL DEFAULT now(),
            by_id uuid REFERENCES users ON DELETE SET NULL,
            note text,
            changes jsonb NOT NULL DEFAULT '{}',
            FOREIGN KEY (organisation_id, ticket_id)
                REFERENCES tickets (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON ticket_entries (organisation_id, ticket_id, id)")
    op.execute("CREATE INDEX ON ticket_entries (by_id)")
    # What happened stays as it was written.
    op.execute("GRANT SELECT, INSERT ON ticket_entries TO chargeweave_app")
    op.execute("ALTER TABLE ticket_entries ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON ticket_entries
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE ticket_entries")
    op.execute("DROP TABLE tickets")
    op.execute("ALTER TABLE alarms DROP CONSTRAINT alarms_organisation_id_id_key")
    op.execute("CREATE INDEX ON alarms (organisation_id, id)")
