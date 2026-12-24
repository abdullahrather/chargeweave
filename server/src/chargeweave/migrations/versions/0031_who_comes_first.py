"""Cars that would leave without enough come before the others."""

from alembic import op

revision = "0031"
down_revision = "0030"


def upgrade() -> None:
    op.execute("ALTER TABLE charging_plans ADD COLUMN comes_first boolean NOT NULL DEFAULT false")
    op.execute("""
        ALTER TABLE power_reasons
            ADD COLUMN comes_first boolean NOT NULL DEFAULT false,
            ADD COLUMN first integer NOT NULL DEFAULT 0
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE power_reasons DROP COLUMN first, DROP COLUMN comes_first")
    op.execute("ALTER TABLE charging_plans DROP COLUMN comes_first")
