"""Contracts of cars, for Plug and Charge."""

from alembic import op

revision = "0078"
down_revision = "0077"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE contract_authorities (
            organisation_id uuid PRIMARY KEY REFERENCES authorities ON DELETE CASCADE,
            root text NOT NULL,
            certificate text NOT NULL,
            -- Encrypted.
            key bytea NOT NULL,
            made_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON contract_authorities TO chargeweave_app")
    op.execute("ALTER TABLE contract_authorities ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON contract_authorities
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # A contract is a card that a car holds. Partners' stations don't know our root.
    op.execute("""
        ALTER TABLE cards
            ADD contract_serial text,
            ADD contract_ends_at timestamptz,
            ADD CONSTRAINT cards_contract_check CHECK (
                (contract_serial IS NULL) = (contract_ends_at IS NULL)
                AND (contract_serial IS NULL OR NOT at_partners)
            )
    """)


def downgrade() -> None:
    op.execute("DELETE FROM cards WHERE contract_serial IS NOT NULL")
    op.execute("ALTER TABLE cards DROP contract_serial, DROP contract_ends_at")
    op.execute("DROP TABLE contract_authorities")
