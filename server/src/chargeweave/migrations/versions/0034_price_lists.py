"""What charging costs drivers, and since when."""

from alembic import op

revision = "0034"
down_revision = "0033"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE price_lists (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            usual boolean NOT NULL DEFAULT false,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, id),
            UNIQUE (organisation_id, name)
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX price_lists_usual_idx ON price_lists (organisation_id) WHERE usual"
    )
    op.execute("""
        CREATE TABLE price_list_versions (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            price_list_id uuid NOT NULL,
            valid_from timestamptz NOT NULL,
            prices jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (organisation_id, price_list_id)
                REFERENCES price_lists (organisation_id, id) ON DELETE CASCADE,
            UNIQUE (organisation_id, price_list_id, valid_from)
        )
    """)
    # Versions are never changed: what was charged has to stay explainable.
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON price_lists TO chargeweave_app")
    op.execute("GRANT SELECT, INSERT, DELETE ON price_list_versions TO chargeweave_app")
    for table in ("price_lists", "price_list_versions"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    op.execute("""
        CREATE POLICY only_before_it_counts ON price_list_versions
        AS RESTRICTIVE FOR DELETE USING (valid_from > now())
    """)
    for table in ("sites", "stations"):
        op.execute(f"""
            ALTER TABLE {table} ADD COLUMN price_list_id uuid,
            ADD FOREIGN KEY (organisation_id, price_list_id)
                REFERENCES price_lists (organisation_id, id) ON DELETE SET NULL (price_list_id)
        """)
        op.execute(f"CREATE INDEX ON {table} (organisation_id, price_list_id)")


def downgrade() -> None:
    op.execute("ALTER TABLE stations DROP COLUMN price_list_id")
    op.execute("ALTER TABLE sites DROP COLUMN price_list_id")
    op.execute("DROP TABLE price_list_versions")
    op.execute("DROP TABLE price_lists")
