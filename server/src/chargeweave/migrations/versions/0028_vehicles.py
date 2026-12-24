"""The vehicles of a fleet, the cards that belong to them, and which one each session was for."""

from alembic import op

revision = "0028"
down_revision = "0027"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE vehicles (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            plate text,
            battery_kwh integer CHECK (battery_kwh > 0),
            site_id uuid,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, id),
            UNIQUE (organisation_id, name),
            UNIQUE (organisation_id, plate),
            FOREIGN KEY (organisation_id, site_id)
                REFERENCES sites (organisation_id, id) ON DELETE SET NULL (site_id)
        )
    """)
    op.execute("CREATE INDEX ON vehicles (organisation_id, site_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON vehicles TO chargeweave_app")
    op.execute("ALTER TABLE vehicles ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON vehicles
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    for table in ("cards", "charging_sessions"):
        op.execute(f"""
            ALTER TABLE {table} ADD COLUMN vehicle_id uuid,
                ADD FOREIGN KEY (organisation_id, vehicle_id)
                    REFERENCES vehicles (organisation_id, id) ON DELETE SET NULL (vehicle_id)
        """)
    op.execute("CREATE INDEX ON cards (organisation_id, vehicle_id) WHERE vehicle_id IS NOT NULL")
    op.execute("""
        CREATE INDEX ON charging_sessions (organisation_id, vehicle_id, id)
        WHERE vehicle_id IS NOT NULL
    """)
    # The card may get another vehicle later. The session was for the one it had then.
    op.execute("""
        CREATE FUNCTION remember_vehicle() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            SELECT vehicle_id INTO NEW.vehicle_id FROM public.cards
            WHERE organisation_id = NEW.organisation_id AND number = NEW.card_number;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER remember_vehicle BEFORE INSERT ON charging_sessions
        FOR EACH ROW WHEN (NEW.card_number IS NOT NULL)
        EXECUTE FUNCTION remember_vehicle()
    """)
    # In OCPP 2.0.1 the card may come after the session has begun.
    op.execute("""
        CREATE TRIGGER remember_vehicle_later BEFORE UPDATE OF card_number ON charging_sessions
        FOR EACH ROW WHEN (NEW.card_number IS DISTINCT FROM OLD.card_number)
        EXECUTE FUNCTION remember_vehicle()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER remember_vehicle_later ON charging_sessions")
    op.execute("DROP TRIGGER remember_vehicle ON charging_sessions")
    op.execute("DROP FUNCTION remember_vehicle")
    op.execute("ALTER TABLE charging_sessions DROP COLUMN vehicle_id")
    op.execute("ALTER TABLE cards DROP COLUMN vehicle_id")
    op.execute("DROP TABLE vehicles")
