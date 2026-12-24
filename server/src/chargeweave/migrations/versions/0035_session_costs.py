"""What each charging session costs, and by which prices."""

from alembic import op

revision = "0035"
down_revision = "0034"


def upgrade() -> None:
    # Sessions point at the prices they were charged by, so a list is only hidden.
    op.execute("ALTER TABLE price_lists ADD COLUMN deleted_at timestamptz")
    op.execute("ALTER TABLE price_lists DROP CONSTRAINT price_lists_organisation_id_name_key")
    op.execute("""
        CREATE UNIQUE INDEX price_lists_name_idx ON price_lists (organisation_id, name)
        WHERE deleted_at IS NULL
    """)
    op.execute("REVOKE DELETE ON price_lists FROM chargeweave_app")
    op.execute("ALTER TABLE price_list_versions ADD UNIQUE (organisation_id, id)")
    op.execute("""
        ALTER TABLE charging_sessions
            ADD COLUMN price_version_id uuid,
            ADD COLUMN cost_due boolean NOT NULL DEFAULT false,
            ADD FOREIGN KEY (organisation_id, price_version_id)
                REFERENCES price_list_versions (organisation_id, id)
    """)
    op.execute("""
        CREATE INDEX charging_sessions_price_version_id_idx
        ON charging_sessions (organisation_id, price_version_id)
        WHERE price_version_id IS NOT NULL
    """)
    op.execute(
        "CREATE INDEX charging_sessions_cost_due_idx ON charging_sessions (id) WHERE cost_due"
    )
    # The prices that counted when the car began, however late the station reports it. A station
    # whose clock is ahead gets no prices that don't count yet.
    op.execute("""
        CREATE FUNCTION choose_prices() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            list uuid;
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                SELECT price_list_id INTO list FROM public.price_list_versions
                WHERE organisation_id = NEW.organisation_id AND id = OLD.price_version_id;
            END IF;
            IF list IS NULL THEN  -- a new session, or one without prices so far
                SELECT coalesce(stations.price_list_id, sites.price_list_id, usual.id) INTO list
                FROM public.stations
                JOIN public.sites ON sites.id = stations.site_id
                LEFT JOIN public.price_lists AS usual
                    ON usual.organisation_id = stations.organisation_id AND usual.usual
                WHERE stations.organisation_id = NEW.organisation_id
                    AND stations.id = NEW.station_id;
            END IF;
            NEW.price_version_id = coalesce(
                (
                    SELECT id FROM public.price_list_versions
                    WHERE organisation_id = NEW.organisation_id AND price_list_id = list
                        AND valid_from <= least(NEW.started_at, now())
                    ORDER BY valid_from DESC LIMIT 1
                ),
                NEW.price_version_id
            );
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER choose_prices BEFORE INSERT ON charging_sessions
        FOR EACH ROW EXECUTE FUNCTION choose_prices()
    """)
    op.execute("""
        CREATE TRIGGER choose_prices_again BEFORE UPDATE OF started_at ON charging_sessions
        FOR EACH ROW WHEN (NEW.started_at IS DISTINCT FROM OLD.started_at)
        EXECUTE FUNCTION choose_prices()
    """)
    op.execute("""
        CREATE TABLE session_costs (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            session_id uuid NOT NULL,
            worked_out_at timestamptz NOT NULL DEFAULT now(),
            price_version_id uuid NOT NULL,
            currency text NOT NULL,
            total bigint NOT NULL CHECK (total >= 0),
            tax bigint NOT NULL CHECK (tax BETWEEN 0 AND total),
            lines jsonb NOT NULL,
            FOREIGN KEY (organisation_id, session_id)
                REFERENCES charging_sessions (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, price_version_id)
                REFERENCES price_list_versions (organisation_id, id)
        )
    """)
    op.execute("CREATE INDEX ON session_costs (organisation_id, session_id, id)")
    op.execute("CREATE INDEX ON session_costs (organisation_id, price_version_id)")
    # A new result comes beside the old one.
    op.execute("GRANT SELECT, INSERT ON session_costs TO chargeweave_app")
    op.execute("ALTER TABLE session_costs ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON session_costs
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Of all organisations, so the server's own login can't look for itself.
    op.execute("""
        CREATE FUNCTION costs_due(most integer)
        RETURNS TABLE (organisation_id uuid, session_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT sessions.organisation_id, sessions.id
            FROM public.charging_sessions AS sessions
            WHERE cost_due ORDER BY id LIMIT most;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION costs_due FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION costs_due TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION costs_due")
    op.execute("DROP TABLE session_costs")
    op.execute("DROP TRIGGER choose_prices_again ON charging_sessions")
    op.execute("DROP TRIGGER choose_prices ON charging_sessions")
    op.execute("DROP FUNCTION choose_prices")
    op.execute("""
        ALTER TABLE charging_sessions DROP COLUMN price_version_id, DROP COLUMN cost_due
    """)
    op.execute(
        "ALTER TABLE price_list_versions DROP CONSTRAINT price_list_versions_organisation_id_id_key"
    )
    op.execute("GRANT DELETE ON price_lists TO chargeweave_app")
    op.execute("DELETE FROM price_lists WHERE deleted_at IS NOT NULL")
    op.execute("DROP INDEX price_lists_name_idx")
    op.execute("ALTER TABLE price_lists DROP COLUMN deleted_at")
    op.execute("ALTER TABLE price_lists ADD UNIQUE (organisation_id, name)")
