"""An organisation's own colour and logo, for what its guests see."""

from alembic import op

revision = "0074"
down_revision = "0073"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE logos (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            id uuid NOT NULL UNIQUE,
            width integer NOT NULL,
            height integer NOT NULL,
            on_dark boolean NOT NULL,
            image bytea NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (organisation_id, id)
        )
    """)
    # A PNG is packed already.
    op.execute("ALTER TABLE logos ALTER COLUMN image SET STORAGE EXTERNAL")
    op.execute("GRANT SELECT, INSERT, DELETE ON logos TO chargeweave_app")
    op.execute("ALTER TABLE logos ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON logos
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        ALTER TABLE organisations
            ADD COLUMN colour text,
            ADD COLUMN logo_id uuid,
            ADD CONSTRAINT organisations_colour_check CHECK (colour ~ '^#[0-9a-f]{6}$'),
            ADD CONSTRAINT organisations_logo_fkey
                FOREIGN KEY (id, logo_id) REFERENCES logos (organisation_id, id)
    """)
    # Whoever is shown a logo knows only its id.
    op.execute("""
        CREATE FUNCTION find_logo(which uuid) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT organisation_id FROM public.logos WHERE id = which;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION find_logo FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_logo TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_logo")
    op.execute("""
        ALTER TABLE organisations
            DROP CONSTRAINT organisations_logo_fkey, DROP COLUMN logo_id, DROP COLUMN colour
    """)
    op.execute("DROP TABLE logos")
