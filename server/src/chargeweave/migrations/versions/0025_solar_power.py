"""What buildings took or fed back at other times, and what electricity costs a site besides."""

from alembic import op

revision = "0025"
down_revision = "0024"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE sites
            -- In cents for a kWh.
            ADD COLUMN on_top numeric(5, 2) NOT NULL DEFAULT 0 CHECK (on_top >= 0),
            ADD COLUMN fed_in numeric(5, 2) NOT NULL DEFAULT 0 CHECK (fed_in >= 0)
    """)
    op.execute("""
        CREATE TABLE building_quarters (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            circuit_id uuid NOT NULL REFERENCES circuits ON DELETE CASCADE,
            starts_at timestamptz NOT NULL,
            -- Of all phases, and of all readings in this quarter of an hour. Below zero when solar
            -- power is left over.
            amps numeric(12, 1) NOT NULL,
            readings integer NOT NULL,
            PRIMARY KEY (circuit_id, starts_at)
        )
    """)
    op.execute("CREATE INDEX ON building_quarters (organisation_id)")
    op.execute("GRANT SELECT, DELETE ON building_quarters TO chargeweave_app")
    op.execute("ALTER TABLE building_quarters ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON building_quarters
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        CREATE FUNCTION add_to_building_quarter() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
            quarter timestamptz := date_bin('15 minutes', NEW.at, 'epoch');
            is_new boolean;
        BEGIN
            INSERT INTO public.building_quarters AS q
            VALUES (NEW.organisation_id, NEW.circuit_id, quarter,
                NEW.amps[1] + NEW.amps[2] + NEW.amps[3], 1)
            ON CONFLICT (circuit_id, starts_at) DO UPDATE
            SET amps = q.amps + excluded.amps, readings = q.readings + 1
            RETURNING q.readings = 1 INTO is_new;
            IF is_new THEN
                DELETE FROM public.building_quarters q
                WHERE q.circuit_id = NEW.circuit_id AND q.starts_at < quarter - interval '10 days';
            END IF;
            RETURN NULL;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER add_to_building_quarter AFTER INSERT ON building_readings
        FOR EACH ROW EXECUTE FUNCTION add_to_building_quarter()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER add_to_building_quarter ON building_readings")
    op.execute("DROP FUNCTION add_to_building_quarter")
    op.execute("DROP TABLE building_quarters")
    op.execute("ALTER TABLE sites DROP COLUMN on_top, DROP COLUMN fed_in")
