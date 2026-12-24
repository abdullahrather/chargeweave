"""Telling the phone of a guest what became of the car."""

from alembic import op

revision = "0044"
down_revision = "0043"


def upgrade() -> None:
    # Firebase's name for the app on that phone, only until the last message, and what it was told.
    op.execute("""
        ALTER TABLE payments
            ADD COLUMN phone text,
            ADD COLUMN phone_told text[] NOT NULL DEFAULT '{}'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE payments DROP COLUMN phone, DROP COLUMN phone_told")
