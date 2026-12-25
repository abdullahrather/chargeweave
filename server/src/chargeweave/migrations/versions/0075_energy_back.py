"""What cars give back, apart from what they take."""

from alembic import op

revision = "0075"
down_revision = "0074"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE meter_readings
            ADD COLUMN returned_wh numeric(14, 3),
            ADD COLUMN returned_w numeric(10, 1)
    """)
    op.execute("""
        ALTER TABLE charging_sessions
            ADD COLUMN returned_meter_wh numeric(14, 3),
            ADD COLUMN returned_wh numeric(14, 3) NOT NULL DEFAULT 0,
            ADD COLUMN returned_w numeric(10, 1)
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE charging_sessions
            DROP COLUMN returned_w, DROP COLUMN returned_wh, DROP COLUMN returned_meter_wh
    """)
    op.execute("ALTER TABLE meter_readings DROP COLUMN returned_w, DROP COLUMN returned_wh")
