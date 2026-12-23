"""Names in the order people expect: "Bay 2" before "Bay 10"."""

from alembic import op

revision = "0015"
down_revision = "0014"


def upgrade() -> None:
    op.execute("CREATE COLLATION natural_order (provider = icu, locale = 'und-u-kn')")


def downgrade() -> None:
    op.execute("DROP COLLATION natural_order")
