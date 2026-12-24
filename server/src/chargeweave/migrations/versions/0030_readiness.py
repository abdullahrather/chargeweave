"""An alarm for vehicles that won't have enough when they leave."""

from alembic import op

revision = "0030"
down_revision = "0029"


def upgrade() -> None:
    op.execute("ALTER TABLE organisations ADD COLUMN alarm_at_risk_minutes integer DEFAULT 120")
    op.execute("""
        CREATE INDEX charging_sessions_of_vehicles_idx
        ON charging_sessions (organisation_id, vehicle_id)
        WHERE ended_at IS NULL AND vehicle_id IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("DROP INDEX charging_sessions_of_vehicles_idx")
    op.execute("ALTER TABLE organisations DROP COLUMN alarm_at_risk_minutes")
