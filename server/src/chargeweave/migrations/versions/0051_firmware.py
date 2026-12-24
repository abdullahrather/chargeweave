"""New firmware for all stations of a model, in waves."""

from alembic import op

revision = "0051"
down_revision = "0050"


def upgrade() -> None:
    # A wave is the share of the stations that have had their turn at its end, in percent.
    op.execute("""
        CREATE TABLE firmware_campaigns (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            vendor text NOT NULL,
            model text NOT NULL,
            version text NOT NULL,
            address text NOT NULL,
            waves integer[] NOT NULL,
            wait_hours integer NOT NULL CHECK (wait_hours >= 0),
            most_failures integer NOT NULL CHECK (most_failures > 0),
            wave integer NOT NULL DEFAULT 0,
            wave_ended_at timestamptz,
            known_failures integer NOT NULL DEFAULT 0,
            started_by uuid REFERENCES users ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            paused_at timestamptz,
            paused_for text CHECK (paused_for IN ('person', 'failures')),
            stopped_at timestamptz,
            finished_at timestamptz,
            CONSTRAINT firmware_campaigns_paused_check
                CHECK ((paused_at IS NULL) = (paused_for IS NULL)),
            UNIQUE (organisation_id, id)
        )
    """)
    # Two at once would undo each other's work.
    op.execute("""
        CREATE UNIQUE INDEX firmware_campaigns_running_idx
        ON firmware_campaigns (organisation_id, vendor, model) WHERE finished_at IS NULL
    """)
    op.execute("CREATE INDEX ON firmware_campaigns (started_by)")
    op.execute("""
        CREATE TABLE firmware_updates (
            campaign_id uuid NOT NULL,
            station_id uuid NOT NULL,
            organisation_id uuid NOT NULL,
            place integer NOT NULL,
            status text NOT NULL DEFAULT 'waiting' CHECK (status IN (
                'waiting', 'asked', 'downloading', 'installing', 'done', 'failed', 'cancelled'
            )),
            failure text,
            answer text,
            command_id uuid REFERENCES station_commands ON DELETE SET NULL,
            asked_at timestamptz,
            ended_at timestamptz,
            PRIMARY KEY (campaign_id, station_id),
            CONSTRAINT firmware_updates_failure_check
                CHECK ((status = 'failed') = (failure IS NOT NULL)),
            FOREIGN KEY (organisation_id, campaign_id)
                REFERENCES firmware_campaigns (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON firmware_updates (campaign_id, place)")
    op.execute("CREATE INDEX ON firmware_updates (organisation_id, station_id)")
    op.execute("CREATE INDEX ON firmware_updates (command_id)")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON firmware_campaigns, firmware_updates TO chargeweave_app"
    )
    for table in ("firmware_campaigns", "firmware_updates"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    op.execute("""
        CREATE FUNCTION unfinished_firmware_campaigns()
        RETURNS TABLE (organisation_id uuid, id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id, id FROM public.firmware_campaigns WHERE finished_at IS NULL
            ORDER BY id;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION unfinished_firmware_campaigns FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION unfinished_firmware_campaigns TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION unfinished_firmware_campaigns")
    op.execute("DROP TABLE firmware_updates")
    op.execute("DROP TABLE firmware_campaigns")
    op.execute("DELETE FROM station_commands WHERE command ->> 'kind' = 'update_firmware'")
