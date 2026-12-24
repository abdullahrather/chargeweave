"""Our cards may charge at the stations of roaming partners."""

from alembic import op

revision = "0061"
down_revision = "0060"


def upgrade() -> None:
    op.execute("ALTER TABLE cards ADD COLUMN at_partners boolean NOT NULL DEFAULT false")
    op.execute("""
        ALTER TABLE roaming_objects
            DROP CONSTRAINT roaming_objects_kind_check,
            ADD CONSTRAINT roaming_objects_kind_check
                CHECK (kind IN ('location', 'evse', 'tariff', 'session', 'cdr', 'token'))
    """)


def downgrade() -> None:
    op.execute("DELETE FROM roaming_objects WHERE kind = 'token'")
    op.execute("""
        ALTER TABLE roaming_objects
            DROP CONSTRAINT roaming_objects_kind_check,
            ADD CONSTRAINT roaming_objects_kind_check
                CHECK (kind IN ('location', 'evse', 'tariff', 'session', 'cdr'))
    """)
    op.execute("ALTER TABLE cards DROP COLUMN at_partners")
