"""Batteries that stay at a site."""

from alembic import op

revision = "0026"
down_revision = "0025"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE batteries (
            circuit_id uuid PRIMARY KEY REFERENCES circuits ON DELETE CASCADE,
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            kwh integer NOT NULL CHECK (kwh > 0),
            kw integer NOT NULL CHECK (kw > 0),
            key_hash bytea,
            -- What it last said about itself. All watts are below zero when it gives power.
            percent numeric(4, 1),
            watts integer,
            reported_at timestamptz,
            -- What the planner wants it to do.
            planned_watts integer NOT NULL DEFAULT 0,
            planned_until timestamptz,
            -- What load management lets it do, for the next time it asks.
            next_watts integer NOT NULL DEFAULT 0,
            next_until timestamptz,
            -- What it was told the last time.
            told_watts integer NOT NULL DEFAULT 0,
            told_until timestamptz,
            -- More than that, from before. If it didn't hear the last answer, it still counts.
            before_watts integer NOT NULL DEFAULT 0,
            before_until timestamptz
        )
    """)
    op.execute("CREATE INDEX ON batteries (organisation_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON batteries TO chargeweave_app")
    op.execute("ALTER TABLE batteries ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON batteries
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Past the row-level security, so it checks the key itself.
    op.execute("""
        CREATE FUNCTION hear_battery(
            organisation uuid, circuit uuid, its_key_hash bytea, its_percent numeric,
            its_watts integer, good_for interval
        ) RETURNS integer
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
            battery public.batteries;
            order_now integer;
        BEGIN
            SELECT * INTO battery FROM public.batteries
            WHERE organisation_id = organisation AND circuit_id = circuit
                AND key_hash = its_key_hash
            FOR UPDATE;
            IF NOT FOUND THEN
                RETURN NULL;
            END IF;
            order_now := CASE WHEN battery.next_until > now() THEN battery.next_watts ELSE 0 END;
            IF battery.told_watts > order_now THEN
                IF battery.before_until > now() THEN
                    battery.before_watts := greatest(battery.before_watts, battery.told_watts);
                    battery.before_until := greatest(battery.before_until, battery.told_until);
                ELSE
                    battery.before_watts := battery.told_watts;
                    battery.before_until := battery.told_until;
                END IF;
            END IF;
            UPDATE public.batteries
            SET percent = its_percent, watts = its_watts, reported_at = now(),
                told_watts = order_now, told_until = now() + good_for,
                before_watts = battery.before_watts, before_until = battery.before_until
            WHERE circuit_id = circuit;
            RETURN order_now;
        END $$
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION hear_battery FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION hear_battery TO chargeweave_app")
    op.execute("""
        CREATE FUNCTION sites_with_batteries()
        RETURNS TABLE (organisation_id uuid, site_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT DISTINCT circuits.organisation_id, circuits.site_id
            FROM public.batteries JOIN public.circuits ON circuits.id = batteries.circuit_id
            WHERE batteries.key_hash IS NOT NULL;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION sites_with_batteries FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION sites_with_batteries TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION sites_with_batteries")
    op.execute("DROP FUNCTION hear_battery")
    op.execute("DROP TABLE batteries")
