"""Cards that may charge, and what a session was started with."""

from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    # Until now every card could charge. Organisations that count on it keep it.
    op.execute("""
        ALTER TABLE organisations
            ADD COLUMN accept_unknown_cards boolean NOT NULL DEFAULT true
    """)
    op.execute("ALTER TABLE organisations ALTER COLUMN accept_unknown_cards SET DEFAULT false")
    op.execute("""
        CREATE TABLE cards (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            number text NOT NULL,
            label text NOT NULL,
            blocked boolean NOT NULL DEFAULT false,
            expires_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, number)
        )
    """)
    op.execute("CREATE INDEX ON cards (organisation_id, id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON cards TO chargeweave_app")
    op.execute("ALTER TABLE cards ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON cards
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("ALTER TABLE charging_sessions ADD COLUMN card_number text")
    op.execute("""
        ALTER TABLE station_commands
            ADD COLUMN asked_by uuid REFERENCES users ON DELETE SET NULL,
            ADD COLUMN card_number text
    """)
    op.execute("CREATE INDEX ON station_commands (asked_by)")
    op.execute("""
        CREATE UNIQUE INDEX station_commands_card_number_idx
        ON station_commands (station_id, card_number) WHERE card_number IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("DROP INDEX station_commands_card_number_idx")
    op.execute("ALTER TABLE station_commands DROP COLUMN asked_by, DROP COLUMN card_number")
    op.execute("ALTER TABLE charging_sessions DROP COLUMN card_number")
    op.execute("DROP TABLE cards")
    op.execute("ALTER TABLE organisations DROP COLUMN accept_unknown_cards")
