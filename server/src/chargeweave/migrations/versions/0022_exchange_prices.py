"""What electricity costs at the exchange, for every quarter of an hour."""

from alembic import op

revision = "0022"
down_revision = "0021"


def upgrade() -> None:
    # The same for everyone, so it belongs to no organisation.
    op.execute("""
        CREATE TABLE exchange_prices (
            starts_at timestamptz PRIMARY KEY,
            euros_per_mwh numeric(8, 2) NOT NULL
        )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON exchange_prices TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP TABLE exchange_prices")
