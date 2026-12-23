"""Alarms: what is wrong at the stations, since when, and who takes care of it."""

from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade() -> None:
    op.execute("ALTER TABLE stations ADD COLUMN status_since timestamptz")
    op.execute("UPDATE stations SET status_since = now() WHERE status IS NOT NULL")
    op.execute("""
        ALTER TABLE organisations
            ADD COLUMN alarm_offline_minutes integer DEFAULT 10,
            ADD COLUMN alarm_fault_minutes integer DEFAULT 2,
            ADD COLUMN alarm_unused_days integer,
            ADD COLUMN alarm_email_minutes integer DEFAULT 15
    """)
    op.execute("ALTER TABLE memberships ADD COLUMN alarm_emails boolean NOT NULL DEFAULT true")
    op.execute("""
        CREATE TABLE alarms (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            kind text NOT NULL,
            site_id uuid NOT NULL,
            station_id uuid,
            detail text,
            since timestamptz NOT NULL,
            raised_at timestamptz NOT NULL DEFAULT now(),
            closed_at timestamptz,
            taken_at timestamptz,
            taken_by uuid REFERENCES users ON DELETE SET NULL,
            emailed_at timestamptz,
            FOREIGN KEY (organisation_id, site_id)
                REFERENCES sites (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON alarms (organisation_id, id)")
    op.execute("CREATE INDEX ON alarms (organisation_id, station_id)")
    op.execute("CREATE INDEX ON alarms (organisation_id, site_id)")
    op.execute("CREATE INDEX ON alarms (taken_by)")
    # Each thing that is wrong has one open alarm.
    op.execute("""
        CREATE UNIQUE INDEX alarms_open_idx ON alarms (organisation_id, kind, site_id, station_id)
        NULLS NOT DISTINCT WHERE closed_at IS NULL
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON alarms TO chargeweave_app")
    op.execute("ALTER TABLE alarms ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON alarms
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Looking for alarms goes through all organisations, one after the other.
    op.execute("""
        CREATE FUNCTION organisations_to_watch() RETURNS SETOF uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id FROM public.stations
            UNION SELECT organisation_id FROM public.alarms WHERE closed_at IS NULL;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION organisations_to_watch FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION organisations_to_watch TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION organisations_to_watch")
    op.execute("DROP TABLE alarms")
    op.execute("ALTER TABLE memberships DROP COLUMN alarm_emails")
    op.execute("""
        ALTER TABLE organisations
            DROP COLUMN alarm_offline_minutes,
            DROP COLUMN alarm_fault_minutes,
            DROP COLUMN alarm_unused_days,
            DROP COLUMN alarm_email_minutes
    """)
    op.execute("ALTER TABLE stations DROP COLUMN status_since")
