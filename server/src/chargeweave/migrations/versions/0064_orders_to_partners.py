"""We tell partners to start and stop charging for our cards."""

from alembic import op

revision = "0064"
down_revision = "0063"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE partner_orders (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            partner_id uuid NOT NULL,
            command jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            response text,
            result text,
            message text,
            answer_by timestamptz NOT NULL,
            FOREIGN KEY (organisation_id, partner_id) REFERENCES partners (organisation_id, id)
                ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX partner_orders_partner_idx ON partner_orders (organisation_id, partner_id)
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON partner_orders TO chargeweave_app")
    op.execute("ALTER TABLE partner_orders ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partner_orders
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE partner_orders")
