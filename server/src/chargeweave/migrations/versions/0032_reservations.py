"""Charging points that are kept for a card for some time."""

from alembic import op

revision = "0032"
down_revision = "0031"


def upgrade() -> None:
    op.execute("ALTER TABLE cards ADD UNIQUE (organisation_id, id)")
    op.execute("DROP INDEX cards_organisation_id_id_idx")
    op.execute("""
        CREATE TABLE reservations (
            id uuid PRIMARY KEY REFERENCES station_commands ON DELETE CASCADE,
            number integer NOT NULL GENERATED ALWAYS AS IDENTITY UNIQUE,
            organisation_id uuid NOT NULL,
            station_id uuid NOT NULL,
            evse integer NOT NULL,
            card_id uuid,
            until timestamptz NOT NULL,
            ended_at timestamptz,
            FOREIGN KEY (organisation_id, station_id)
                REFERENCES stations (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, card_id)
                REFERENCES cards (organisation_id, id) ON DELETE SET NULL (card_id)
        )
    """)
    op.execute("CREATE INDEX ON reservations (organisation_id, station_id)")
    op.execute("CREATE INDEX ON reservations (organisation_id, card_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON reservations TO chargeweave_app")
    op.execute("ALTER TABLE reservations ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON reservations
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE reservations")
    op.execute("CREATE INDEX ON cards (organisation_id, id)")
    op.execute("ALTER TABLE cards DROP CONSTRAINT cards_organisation_id_id_key")
