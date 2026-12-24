"""Where each station is on the plan of its site."""

from alembic import op

revision = "0033"
down_revision = "0032"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE stations ADD COLUMN plan_column integer, ADD COLUMN plan_row integer,
            ADD CONSTRAINT stations_plan_check CHECK ((plan_column IS NULL) = (plan_row IS NULL))
    """)
    op.execute("""
        CREATE UNIQUE INDEX stations_plan_idx
        ON stations (organisation_id, site_id, plan_column, plan_row)
        WHERE plan_column IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE stations DROP COLUMN plan_column, DROP COLUMN plan_row")
