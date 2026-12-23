"""Saves a building's reading in one call: with a thousand meters, eight kept the server busy."""

from alembic import op

revision = "0021"
down_revision = "0020"


def upgrade() -> None:
    # Past the row-level security, so it checks the key itself.
    op.execute("""
        CREATE FUNCTION save_building_reading(
            organisation uuid, circuit uuid, key_hash bytea, measured numeric[],
            recent interval, kept interval
        ) RETURNS TABLE (site_id uuid, takes_more boolean)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
            site uuid;
            highest numeric[];
        BEGIN
            SELECT c.site_id INTO site FROM public.circuits c
            WHERE c.organisation_id = organisation AND c.id = circuit
                AND c.meter_key_hash = key_hash;
            IF site IS NULL THEN
                RETURN;
            END IF;
            SELECT ARRAY[max(r.amps[1]), max(r.amps[2]), max(r.amps[3])] INTO highest
            FROM public.building_readings r
            WHERE r.circuit_id = circuit AND r.at > now() - recent;
            INSERT INTO public.building_readings (organisation_id, circuit_id, amps)
            VALUES (organisation, circuit, measured);
            DELETE FROM public.building_readings r
            WHERE r.circuit_id = circuit AND r.at < now() - kept;
            -- As counted in building.py: whole amps, and nothing for what is fed back.
            RETURN QUERY SELECT site, highest[1] IS NULL OR EXISTS (
                SELECT FROM unnest(measured, highest) AS phase (amps, before)
                WHERE ceil(greatest(amps, 0)) > ceil(greatest(before, 0))
            );
        END $$
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION save_building_reading FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION save_building_reading TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION save_building_reading")
