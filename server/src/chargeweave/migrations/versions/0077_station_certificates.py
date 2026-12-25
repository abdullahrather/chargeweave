"""Certificates of stations, for Plug and Charge."""

from alembic import op

revision = "0077"
down_revision = "0076"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE authorities (
            organisation_id uuid PRIMARY KEY REFERENCES organisations ON DELETE CASCADE,
            root text NOT NULL,
            certificate text NOT NULL,
            -- Encrypted.
            key bytea NOT NULL,
            made_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    # It goes when the authority goes, and stays as long as the station.
    op.execute("""
        CREATE TABLE station_certificates (
            station_id uuid PRIMARY KEY,
            organisation_id uuid NOT NULL REFERENCES authorities ON DELETE CASCADE,
            looked_at timestamptz,
            has_root boolean NOT NULL DEFAULT false,
            serial text,
            until timestamptz,
            issued_at timestamptz,
            installed_at timestamptz,
            refused text CHECK (refused IN ('root', 'request', 'certificate', 'look')),
            answer text,
            CHECK ((serial IS NULL) = (until IS NULL) AND (serial IS NULL) = (issued_at IS NULL)),
            CHECK ((refused IS NULL) = (answer IS NULL)),
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON station_certificates (organisation_id, station_id)")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON authorities, station_certificates"
        " TO chargeweave_app"
    )
    for table in ("authorities", "station_certificates"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)


def downgrade() -> None:
    op.execute("DROP TABLE station_certificates, authorities")
