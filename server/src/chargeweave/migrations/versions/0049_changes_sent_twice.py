"""A change to a ticket can be sent again without happening twice."""

from alembic import op

revision = "0049"
down_revision = "0048"


def upgrade() -> None:
    op.execute("ALTER TABLE ticket_entries ADD sent_as uuid")
    op.execute("ALTER TABLE ticket_entries ADD UNIQUE (organisation_id, ticket_id, sent_as)")


def downgrade() -> None:
    op.execute("ALTER TABLE ticket_entries DROP sent_as")
