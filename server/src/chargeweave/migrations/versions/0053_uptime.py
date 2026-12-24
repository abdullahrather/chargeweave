"""When stations and their connectors were out of use, and maintenance that was planned."""

from alembic import op

revision = "0053"
down_revision = "0052"


def upgrade() -> None:
    # Nothing is known of the time before, so it isn't measured.
    op.execute("ALTER TABLE connectors ADD COLUMN known_since timestamptz NOT NULL DEFAULT now()")
    op.execute("""
        CREATE TABLE downtimes (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            evse integer NOT NULL,
            connector integer NOT NULL,
            state text NOT NULL,
            error text,
            began_at timestamptz NOT NULL,
            ended_at timestamptz,
            CONSTRAINT downtimes_state_check
                CHECK (state IN ('faulted', 'unavailable') OR (state = 'offline' AND evse = 0)),
            CONSTRAINT downtimes_ended_check CHECK (ended_at >= began_at),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    # A station can be offline and faulted, but not faulted and unavailable.
    op.execute("""
        CREATE UNIQUE INDEX downtimes_open_idx
        ON downtimes (station_id, evse, connector, (state = 'offline')) WHERE ended_at IS NULL
    """)
    op.execute("""
        CREATE INDEX downtimes_organisation_id_station_id_began_at_idx
        ON downtimes (organisation_id, station_id, began_at)
    """)
    op.execute("""
        CREATE INDEX downtimes_organisation_id_ended_at_idx
        ON downtimes (organisation_id, ended_at)
    """)
    op.execute("""
        CREATE TABLE maintenance (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            site_id uuid NOT NULL,
            station_id uuid,
            begins_at timestamptz NOT NULL,
            ends_at timestamptz NOT NULL,
            reason text NOT NULL,
            CONSTRAINT maintenance_ends_check CHECK (ends_at > begins_at),
            FOREIGN KEY (organisation_id, site_id)
                REFERENCES sites (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON maintenance (organisation_id, site_id)")
    op.execute("CREATE INDEX ON maintenance (organisation_id, station_id)")
    # What the stations reported can't be changed by the server's own login, only read.
    op.execute("GRANT SELECT ON downtimes TO chargeweave_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON maintenance TO chargeweave_app")
    for table in ("downtimes", "maintenance"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)

    op.execute("""
        CREATE FUNCTION seconds(periods tstzmultirange) RETURNS bigint
        LANGUAGE sql IMMUTABLE SET search_path = pg_catalog, pg_temp
        RETURN (
            SELECT coalesce(round(sum(extract(epoch FROM upper(period) - lower(period)))), 0)
            FROM unnest(periods) AS period
        )
    """)
    # What a station, or one of its connectors, says about itself.
    op.execute("""
        CREATE FUNCTION note_state(
            organisation uuid, station uuid, evse_id integer, connector_id integer,
            new_state text, new_error text
        ) RETURNS void
        LANGUAGE sql SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            UPDATE public.downtimes SET ended_at = greatest(began_at, now())
            WHERE station_id = station AND evse = evse_id AND connector = connector_id
                AND state <> 'offline' AND ended_at IS NULL;
            INSERT INTO public.downtimes
                (organisation_id, station_id, evse, connector, state, error, began_at)
            SELECT organisation, station, evse_id, connector_id, new_state, new_error, now()
            WHERE new_state IN ('faulted', 'unavailable');
        END
    """)
    op.execute("""
        CREATE FUNCTION note_connector() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            PERFORM public.note_state(NEW.organisation_id, NEW.station_id, NEW.evse,
                NEW.connector, NEW.status, NEW.error);
            RETURN NULL;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER note_new_connector AFTER INSERT ON connectors
        FOR EACH ROW EXECUTE FUNCTION note_connector()
    """)
    op.execute("""
        CREATE TRIGGER note_connector AFTER UPDATE OF status ON connectors
        FOR EACH ROW WHEN (NEW.status <> OLD.status) EXECUTE FUNCTION note_connector()
    """)
    op.execute("""
        CREATE FUNCTION note_station() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            PERFORM public.note_state(NEW.organisation_id, NEW.id, 0, 0, NEW.status, NEW.error);
            RETURN NULL;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER note_station AFTER UPDATE OF status ON stations
        FOR EACH ROW WHEN (NEW.status IS DISTINCT FROM OLD.status)
        EXECUTE FUNCTION note_station()
    """)
    # The 11 minutes are SILENCE in inventory.py: who says nothing for so long isn't connected,
    # whatever the connection looks like, and hasn't been since it last said something.
    op.execute("""
        CREATE FUNCTION note_connection() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF OLD.connection_id IS NOT NULL
                AND NEW.last_seen_at > OLD.last_seen_at + interval '11 minutes'
            THEN
                INSERT INTO public.downtimes (organisation_id, station_id, evse, connector,
                    state, began_at, ended_at)
                VALUES (NEW.organisation_id, NEW.id, 0, 0,
                    'offline', OLD.last_seen_at, NEW.last_seen_at);
            END IF;
            IF OLD.connection_id IS NOT NULL AND NEW.connection_id IS NULL THEN
                INSERT INTO public.downtimes (organisation_id, station_id, evse, connector,
                    state, began_at)
                VALUES (NEW.organisation_id, NEW.id, 0, 0, 'offline',
                    CASE WHEN NEW.last_seen_at <= now() - interval '11 minutes'
                        THEN NEW.last_seen_at ELSE now() END);
            ELSIF OLD.connection_id IS NULL AND NEW.connection_id IS NOT NULL THEN
                UPDATE public.downtimes SET ended_at = greatest(began_at, now())
                WHERE station_id = NEW.id AND evse = 0 AND connector = 0
                    AND state = 'offline' AND ended_at IS NULL;
            END IF;
            RETURN NULL;
        END $$
    """)
    # Stations say something all the time. Only what matters here gets as far as the function.
    op.execute("""
        CREATE TRIGGER note_connection AFTER UPDATE OF connection_id, last_seen_at ON stations
        FOR EACH ROW WHEN (
            (OLD.connection_id IS NULL) <> (NEW.connection_id IS NULL)
            OR (OLD.connection_id IS NOT NULL
                AND NEW.last_seen_at > OLD.last_seen_at + interval '11 minutes')
        )
        EXECUTE FUNCTION note_connection()
    """)
    for function in (
        "note_state(uuid, uuid, integer, integer, text, text)",
        "note_connector()",
        "note_station()",
        "note_connection()",
    ):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")

    # What is out of use already.
    op.execute("""
        INSERT INTO downtimes (organisation_id, station_id, evse, connector, state, began_at)
        SELECT organisation_id, id, 0, 0, 'offline', last_seen_at FROM stations
        WHERE connection_id IS NULL AND last_seen_at IS NOT NULL
    """)
    op.execute("""
        INSERT INTO downtimes
            (organisation_id, station_id, evse, connector, state, error, began_at)
        SELECT organisation_id, id, 0, 0, status, error, coalesce(status_since, now())
        FROM stations WHERE status IN ('faulted', 'unavailable')
        UNION ALL
        SELECT organisation_id, station_id, evse, connector, status, error, updated_at
        FROM connectors WHERE status IN ('faulted', 'unavailable')
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER note_connection ON stations")
    op.execute("DROP TRIGGER note_station ON stations")
    op.execute("DROP TRIGGER note_connector ON connectors")
    op.execute("DROP TRIGGER note_new_connector ON connectors")
    op.execute("DROP FUNCTION note_connection")
    op.execute("DROP FUNCTION note_station")
    op.execute("DROP FUNCTION note_connector")
    op.execute("DROP FUNCTION note_state")
    op.execute("DROP FUNCTION seconds")
    op.execute("DROP TABLE maintenance")
    op.execute("DROP TABLE downtimes")
    op.execute("ALTER TABLE connectors DROP COLUMN known_since")
