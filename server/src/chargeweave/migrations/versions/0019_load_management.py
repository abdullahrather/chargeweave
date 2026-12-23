"""What load management needs to know."""

from alembic import op

revision = "0019"
down_revision = "0018"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE charging_limits
            -- When the station last answered.
            ADD COLUMN answered_at timestamptz,
            -- When it was last allowed to charge after it wasn't, or the other way round.
            ADD COLUMN turned_at timestamptz
    """)
    # What the car takes from each of the station's phases, as last reported.
    op.execute("ALTER TABLE charging_sessions ADD COLUMN amps numeric(7, 1)[]")
    # Of all organisations, so the server's own login can't look for itself.
    op.execute("""
        CREATE FUNCTION stations_to_balance()
        RETURNS TABLE (organisation_id uuid, site_id uuid, station_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id, site_id, id FROM public.stations
            WHERE circuit_id IS NOT NULL
                OR EXISTS (SELECT FROM public.charging_limits WHERE station_id = stations.id);
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION stations_to_balance FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION stations_to_balance TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION stations_to_balance")
    op.execute("ALTER TABLE charging_sessions DROP COLUMN amps")
    op.execute("ALTER TABLE charging_limits DROP COLUMN answered_at, DROP COLUMN turned_at")
