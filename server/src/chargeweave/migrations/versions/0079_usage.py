"""Finds the charging sessions of a time, for reports."""

from alembic import op

revision = "0079"
down_revision = "0078"


def upgrade() -> None:
    op.execute("""
        CREATE INDEX charging_sessions_organisation_id_started_at_idx
        ON charging_sessions (organisation_id, started_at)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX charging_sessions_organisation_id_started_at_idx")
