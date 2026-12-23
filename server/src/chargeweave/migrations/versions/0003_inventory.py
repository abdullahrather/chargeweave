"""Sites and the charging stations at them."""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE sites (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            address text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, id)
        )
    """)
    # The site is named together with the organisation, so a station can't be at another
    # organisation's site.
    op.execute("""
        CREATE TABLE stations (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            site_id uuid NOT NULL,
            name text NOT NULL,
            identity text NOT NULL,
            password_hash bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, identity),
            FOREIGN KEY (organisation_id, site_id) REFERENCES sites (organisation_id, id)
        )
    """)
    op.execute("CREATE INDEX ON stations (organisation_id, site_id)")

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON sites, stations TO chargeweave_app")
    for table in ("sites", "stations"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)


def downgrade() -> None:
    op.execute("DROP TABLE stations, sites")
