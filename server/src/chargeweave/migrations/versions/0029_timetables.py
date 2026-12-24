"""When the vehicles of a fleet leave, and what they need by then."""

from alembic import op

revision = "0029"
down_revision = "0028"

SITES = """
    CREATE OR REPLACE FUNCTION sites_to_plan()
    RETURNS TABLE (organisation_id uuid, site_id uuid)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
    BEGIN ATOMIC
        SELECT DISTINCT sites.organisation_id, sites.id
        FROM public.charging_sessions AS sessions
        JOIN public.stations ON stations.id = sessions.station_id
        JOIN public.sites ON sites.id = stations.site_id
        {join}
        WHERE sessions.ended_at IS NULL AND NOT sessions.abandoned
            AND stations.circuit_id IS NOT NULL
            AND (sessions.leaves_at IS NOT NULL OR sites.stay_hours IS NOT NULL {or_else});
    END
"""


def upgrade() -> None:
    op.execute("ALTER TABLE vehicles ADD COLUMN timetable jsonb")
    op.execute(
        SITES.format(
            join="LEFT JOIN public.vehicles ON vehicles.id = sessions.vehicle_id",
            or_else="OR vehicles.timetable IS NOT NULL",
        )
    )


def downgrade() -> None:
    op.execute(SITES.format(join="", or_else=""))
    op.execute("ALTER TABLE vehicles DROP COLUMN timetable")
