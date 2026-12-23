"""Saving the messages of many stations at once, whichever organisations they belong to."""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    # Row-level security shows one organisation at a time. This writes for several, but only for a
    # station whose connection the gateway can name, and says nothing about the others.
    op.execute("""
        CREATE FUNCTION save_station_messages(
            organisations uuid[], stations uuid[], connections uuid[],
            from_stations boolean[], contents text[]
        ) RETURNS TABLE (station_id uuid, connection_id uuid)
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            WITH entries AS (
                SELECT * FROM unnest(organisations, stations, connections, from_stations, contents)
                    WITH ORDINALITY AS e (organisation, station, connection, heard, content, number)
            ),
            connected AS (
                -- Always in the same order, so that two gateways can't block each other.
                SELECT s.organisation_id, s.id, s.connection_id
                FROM public.stations s
                WHERE (s.organisation_id, s.id, s.connection_id)
                    IN (SELECT organisation, station, connection FROM entries)
                ORDER BY s.id
                FOR NO KEY UPDATE
            ),
            seen AS (
                UPDATE public.stations s SET last_seen_at = now()
                FROM connected c
                WHERE s.id = c.id AND c.id IN (SELECT station FROM entries WHERE heard)
            ),
            saved AS (
                INSERT INTO public.station_messages
                    (organisation_id, station_id, from_station, content)
                SELECT e.organisation, e.station, e.heard, e.content
                FROM entries e
                JOIN connected c ON (c.organisation_id, c.id, c.connection_id)
                    = (e.organisation, e.station, e.connection)
                WHERE e.content IS NOT NULL
                ORDER BY e.number
            )
            SELECT c.id, c.connection_id FROM connected c;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION save_station_messages FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION save_station_messages TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION save_station_messages")
