"""What anyone may see: where guests can pay, and which cars can charge there."""

from alembic import op

revision = "0043"
down_revision = "0042"


def upgrade() -> None:
    # What each of its charging points has. Stations don't say so themselves.
    op.execute("""
        ALTER TABLE stations
            ADD COLUMN kilowatts numeric(5, 1) CHECK (kilowatts BETWEEN 1 AND 1000),
            ADD COLUMN plug text CHECK (plug IN ('type_2', 'ccs', 'chademo')),
            ADD CONSTRAINT stations_outlet_check CHECK ((kilowatts IS NULL) = (plug IS NULL))
    """)
    op.execute("""
        CREATE INDEX sites_for_guests_idx ON sites (latitude, longitude)
        WHERE guest_reserve IS NOT NULL
    """)
    # Of all organisations, but nothing that a passer-by couldn't see. The nearest to the middle
    # come first. A point is free if is_free() in cashier.py says so and no car is plugged in, and
    # stations without a price don't count, because guests can't pay there (prices_now()).
    op.execute("""
        CREATE FUNCTION sites_for_guests(
            south float, west float, north float, east float, silence interval, most integer
        ) RETURNS TABLE (
            id uuid, name text, address text, latitude float, longitude float,
            points bigint, free bigint, kilowatts numeric, plugs text[]
        )
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT sites.id, sites.name, sites.address, sites.latitude, sites.longitude,
                there.points, there.free, there.kilowatts, there.plugs
            FROM public.sites CROSS JOIN LATERAL (
                SELECT count(*) AS points,
                    count(*) FILTER (WHERE point.free) AS free,
                    max(stations.kilowatts) AS kilowatts,
                    coalesce(
                        array_agg(DISTINCT stations.plug ORDER BY stations.plug)
                            FILTER (WHERE stations.plug IS NOT NULL),
                        '{}'
                    ) AS plugs
                FROM public.stations CROSS JOIN LATERAL (
                    SELECT bool_and(connectors.status = 'available')
                        AND stations.connection_id IS NOT NULL
                        AND coalesce(stations.last_seen_at > now() - silence, false)
                        AND NOT EXISTS (
                            SELECT FROM public.charging_sessions
                            WHERE charging_sessions.station_id = stations.id
                                AND charging_sessions.evse = connectors.evse
                                AND charging_sessions.ended_at IS NULL
                                AND NOT charging_sessions.abandoned
                        )
                        AND NOT EXISTS (
                            SELECT FROM public.payments
                            WHERE payments.organisation_id = stations.organisation_id
                                AND payments.station_id = stations.id
                                AND payments.evse = connectors.evse
                                AND payments.state = 'reserved'
                                AND payments.session_id IS NULL
                                AND payments.command_id IS NOT NULL
                                AND NOT payments.stop_wanted
                        ) AS free
                    FROM public.connectors
                    WHERE connectors.organisation_id = stations.organisation_id
                        AND connectors.station_id = stations.id
                    GROUP BY connectors.evse
                ) AS point
                WHERE stations.organisation_id = sites.organisation_id
                    AND stations.site_id = sites.id
                    AND EXISTS (
                        SELECT FROM public.price_list_versions
                        WHERE price_list_versions.organisation_id = stations.organisation_id
                            AND price_list_versions.price_list_id = coalesce(
                                stations.price_list_id,
                                sites.price_list_id,
                                (
                                    SELECT price_lists.id FROM public.price_lists
                                    WHERE price_lists.organisation_id = stations.organisation_id
                                        AND price_lists.usual
                                )
                            )
                            AND price_list_versions.valid_from <= now()
                    )
            ) AS there
            WHERE sites.guest_reserve IS NOT NULL AND there.points > 0
                AND sites.latitude BETWEEN south AND north
                AND CASE WHEN west <= east THEN sites.longitude BETWEEN west AND east
                    ELSE sites.longitude >= west OR sites.longitude <= east END
            ORDER BY (sites.latitude - (south + north) / 2) ^ 2
                + ((sites.longitude - (west + east) / 2) * cosd((south + north) / 2)) ^ 2,
                sites.id
            LIMIT most;
        END
    """)
    op.execute("""
        CREATE FUNCTION find_guest_site(which uuid) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id FROM public.sites
            WHERE id = which AND guest_reserve IS NOT NULL;
        END
    """)
    for function in ("sites_for_guests", "find_guest_site"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_guest_site")
    op.execute("DROP FUNCTION sites_for_guests")
    op.execute("DROP INDEX sites_for_guests_idx")
    op.execute("ALTER TABLE stations DROP COLUMN kilowatts, DROP COLUMN plug")
