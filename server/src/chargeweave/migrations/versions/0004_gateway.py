"""What charging stations say about themselves, their connectors, and every message exchanged."""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE stations
            ADD COLUMN connection_id uuid,
            ADD COLUMN last_seen_at timestamptz,
            ADD COLUMN ocpp_version text,
            ADD COLUMN vendor text,
            ADD COLUMN model text,
            ADD COLUMN serial_number text,
            ADD COLUMN firmware_version text,
            ADD COLUMN status text,
            ADD COLUMN error text,
            ADD UNIQUE (organisation_id, id)
    """)
    op.execute("""
        CREATE TABLE connectors (
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            evse integer NOT NULL,
            connector integer NOT NULL,
            status text NOT NULL,
            error text,
            updated_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (station_id, evse, connector),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON connectors (organisation_id, station_id)")
    op.execute("""
        CREATE TABLE station_messages (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            from_station boolean NOT NULL,
            content text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON station_messages (organisation_id, station_id, id)")
    op.execute("CREATE INDEX ON station_messages (created_at)")

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON connectors TO chargeweave_app")
    # What was said stays as it was said.
    op.execute("GRANT SELECT, INSERT ON station_messages TO chargeweave_app")
    for table in ("connectors", "station_messages"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)

    op.execute("""
        CREATE FUNCTION delete_old_station_messages() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            DELETE FROM public.station_messages WHERE created_at < now() - interval '30 days';
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION delete_old_station_messages FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION delete_old_station_messages TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION delete_old_station_messages")
    op.execute("DROP TABLE station_messages, connectors")
    op.execute("""
        ALTER TABLE stations
            DROP CONSTRAINT stations_organisation_id_id_key,
            DROP COLUMN connection_id,
            DROP COLUMN last_seen_at,
            DROP COLUMN ocpp_version,
            DROP COLUMN vendor,
            DROP COLUMN model,
            DROP COLUMN serial_number,
            DROP COLUMN firmware_version,
            DROP COLUMN status,
            DROP COLUMN error
    """)
