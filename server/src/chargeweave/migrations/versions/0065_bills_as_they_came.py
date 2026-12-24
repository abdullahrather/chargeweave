"""Bills of partners in the order in which they came, and those that take others back."""

from alembic import op

revision = "0065"
down_revision = "0064"


def upgrade() -> None:
    op.execute("DROP INDEX partner_bills_began_idx")
    op.execute("CREATE INDEX partner_bills_id_idx ON partner_bills (organisation_id, id)")
    op.execute("""
        CREATE INDEX partner_bills_credits_idx
        ON partner_bills (organisation_id, country_code, party_id, credits)
        WHERE credits IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("DROP INDEX partner_bills_credits_idx")
    op.execute("DROP INDEX partner_bills_id_idx")
    op.execute("""
        CREATE INDEX partner_bills_began_idx
        ON partner_bills (organisation_id, began_at DESC, id)
    """)
