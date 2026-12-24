"""Lets an organisation be deleted whose sessions have a cost.

Which table PostgreSQL clears first depends on the order in which the tables were made, so prices
may go before the sessions that point at them. That is fine as long as both are gone in the end.
"""

from alembic import op

revision = "0037"
down_revision = "0036"

TABLES = ("charging_sessions", "session_costs")


def _alter(how: str) -> None:
    for table in TABLES:
        op.execute(f"""
            ALTER TABLE {table}
            ALTER CONSTRAINT {table}_organisation_id_price_version_id_fkey {how}
        """)


def upgrade() -> None:
    _alter("DEFERRABLE INITIALLY DEFERRED")


def downgrade() -> None:
    _alter("NOT DEFERRABLE")
