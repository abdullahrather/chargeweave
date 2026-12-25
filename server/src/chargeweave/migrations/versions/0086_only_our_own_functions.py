"""Nobody but the server's own role runs a function with the owner's rights."""

from alembic import op

revision = "0086"
down_revision = "0085"


def upgrade() -> None:
    # Its trigger goes on: that was allowed when it was made.
    op.execute("REVOKE EXECUTE ON FUNCTION add_to_building_quarter() FROM PUBLIC")


def downgrade() -> None:
    op.execute("GRANT EXECUTE ON FUNCTION add_to_building_quarter() TO PUBLIC")
