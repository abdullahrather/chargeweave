"""Drivers whose car itself says who pays, which OCPI 2.3.0 has a kind of token for."""

from alembic import op

revision = "0066"
down_revision = "0065"


def _allow(types: str) -> None:
    op.execute(f"""
        ALTER TABLE partner_tokens
            DROP CONSTRAINT partner_tokens_type_check,
            ADD CONSTRAINT partner_tokens_type_check CHECK (type IN ({types}))
    """)


def upgrade() -> None:
    _allow("'AD_HOC_USER', 'APP_USER', 'EMAID', 'OTHER', 'RFID'")


def downgrade() -> None:
    op.execute("DELETE FROM partner_tokens WHERE type = 'EMAID'")
    _allow("'AD_HOC_USER', 'APP_USER', 'OTHER', 'RFID'")
