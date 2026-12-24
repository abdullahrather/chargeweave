"""How long cars stay and what they need: usually at a site, and one car's driver."""

from alembic import op

revision = "0023"
down_revision = "0022"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE sites
            ADD COLUMN stay_hours integer,
            ADD COLUMN stay_kwh integer,
            ADD CONSTRAINT sites_stay_check CHECK ((stay_hours IS NULL) = (stay_kwh IS NULL))
    """)
    op.execute("""
        ALTER TABLE charging_sessions
            ADD COLUMN leaves_at timestamptz,
            ADD COLUMN wanted_kwh integer,
            ADD CONSTRAINT charging_sessions_wish_check
                CHECK ((leaves_at IS NULL) = (wanted_kwh IS NULL))
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE charging_sessions DROP COLUMN leaves_at, DROP COLUMN wanted_kwh")
    op.execute("ALTER TABLE sites DROP COLUMN stay_hours, DROP COLUMN stay_kwh")
