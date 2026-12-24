"""When cars should charge, as the planner worked it out."""

from alembic import op

revision = "0024"
down_revision = "0023"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE charging_plans (
            session_id uuid PRIMARY KEY,
            organisation_id uuid NOT NULL,
            planned_at timestamptz NOT NULL,
            until timestamptz NOT NULL,
            amps integer CHECK (amps >= 0),
            car_amps integer NOT NULL CHECK (car_amps > 0),
            car_phases text NOT NULL,
            starts_at timestamptz NOT NULL,
            quarters integer[] NOT NULL,
            FOREIGN KEY (organisation_id, session_id)
                REFERENCES charging_sessions (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON charging_plans (organisation_id, session_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON charging_plans TO chargeweave_app")
    op.execute("ALTER TABLE charging_plans ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON charging_plans
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Of all organisations, so the server's own login can't look for itself.
    op.execute("""
        CREATE FUNCTION sites_to_plan()
        RETURNS TABLE (organisation_id uuid, site_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT DISTINCT sites.organisation_id, sites.id
            FROM public.charging_sessions AS sessions
            JOIN public.stations ON stations.id = sessions.station_id
            JOIN public.sites ON sites.id = stations.site_id
            WHERE sessions.ended_at IS NULL AND NOT sessions.abandoned
                AND stations.circuit_id IS NOT NULL
                AND (sessions.leaves_at IS NOT NULL OR sites.stay_hours IS NOT NULL);
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION sites_to_plan FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION sites_to_plan TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION sites_to_plan")
    op.execute("DROP TABLE charging_plans")
