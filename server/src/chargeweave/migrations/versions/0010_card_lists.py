"""Which stations keep the organisation's cards themselves."""

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.execute("ALTER TABLE organisations ADD COLUMN cards_version integer NOT NULL DEFAULT 0")
    op.execute("""
        UPDATE organisations SET cards_version = 1
        WHERE EXISTS (SELECT FROM cards WHERE organisation_id = organisations.id)
    """)
    op.execute("""
        ALTER TABLE stations
            ADD COLUMN cards_version integer NOT NULL DEFAULT 0,
            ADD COLUMN card_list_number integer NOT NULL DEFAULT 0
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE stations DROP COLUMN cards_version, DROP COLUMN card_list_number")
    op.execute("ALTER TABLE organisations DROP COLUMN cards_version")
