"""What the settings of a model's stations should be, and what the stations say they are."""

from alembic import op

revision = "0052"
down_revision = "0051"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE model_settings (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            vendor text NOT NULL,
            model text NOT NULL,
            name text NOT NULL,
            value text NOT NULL,
            PRIMARY KEY (organisation_id, vendor, model, name)
        )
    """)
    op.execute("""
        CREATE TABLE station_settings (
            station_id uuid NOT NULL,
            organisation_id uuid NOT NULL,
            name text NOT NULL,
            known boolean NOT NULL,
            value text,
            read_at timestamptz NOT NULL,
            asked_at timestamptz,
            answer text,
            PRIMARY KEY (station_id, name),
            CONSTRAINT station_settings_value_check CHECK (known OR value IS NULL),
            CONSTRAINT station_settings_answer_check
                CHECK (answer IS NULL OR asked_at IS NOT NULL),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON station_settings (organisation_id, station_id)")
    for table in ("model_settings", "station_settings"):
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO chargeweave_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)


def downgrade() -> None:
    op.execute("DROP TABLE station_settings")
    op.execute("DROP TABLE model_settings")
