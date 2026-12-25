"""What is measured about all organisations together: numbers, and nothing about anyone."""

from alembic import op

revision = "0082"
down_revision = "0081"


def upgrade() -> None:
    op.execute("""
        CREATE INDEX charging_sessions_going_on_idx ON charging_sessions (id)
        WHERE ended_at IS NULL AND NOT abandoned
    """)
    # The 11 minutes are SILENCE in inventory.py, the 12 seconds PATIENCE in gateways.py.
    op.execute("""
        CREATE FUNCTION network_measures() RETURNS TABLE (
            stations bigint, stations_online bigint, sessions bigint, alarms bigint,
            gateways bigint, unbilled_for double precision, untold_for double precision,
            database_bytes bigint
        )
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT
                (SELECT count(*) FROM public.stations),
                (SELECT count(*) FROM public.stations
                    WHERE connection_id IS NOT NULL
                    AND last_seen_at > now() - interval '11 minutes'),
                (SELECT count(*) FROM public.charging_sessions
                    WHERE ended_at IS NULL AND NOT abandoned),
                (SELECT count(*) FROM public.alarms WHERE closed_at IS NULL),
                (SELECT count(*) FROM public.gateways
                    WHERE seen_at > now() - interval '12 seconds'),
                (SELECT coalesce(extract(epoch FROM now() - min(ended_at)), 0)
                    FROM public.charging_sessions WHERE cost_due),
                (SELECT coalesce(extract(epoch FROM now() - min(deliveries.next_at)), 0)
                    FROM public.webhook_deliveries AS deliveries
                    JOIN public.webhooks ON webhooks.id = deliveries.webhook_id
                    WHERE deliveries.state = 'waiting' AND deliveries.next_at < now()
                    AND webhooks.paused IS NULL
                    AND (webhooks.rests_until IS NULL OR webhooks.rests_until <= now())),
                pg_database_size(current_database());
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION network_measures FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION network_measures TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION network_measures")
    op.execute("DROP INDEX charging_sessions_going_on_idx")
