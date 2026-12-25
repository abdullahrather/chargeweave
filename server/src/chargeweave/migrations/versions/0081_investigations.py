"""What the AI found out about alarms and tickets."""

from alembic import op

revision = "0081"
down_revision = "0080"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE investigations (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            alarm_id uuid,
            ticket_id uuid,
            report jsonb NOT NULL,
            -- Those the report rests on. Kept here, because stations' messages are deleted earlier.
            messages jsonb NOT NULL,
            lookups jsonb NOT NULL,
            model text NOT NULL,
            input_tokens integer NOT NULL,
            output_tokens integer NOT NULL,
            made_by uuid REFERENCES users ON DELETE SET NULL,
            made_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT investigations_check CHECK (num_nonnulls(alarm_id, ticket_id) = 1),
            FOREIGN KEY (organisation_id, alarm_id)
                REFERENCES alarms (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, ticket_id)
                REFERENCES tickets (organisation_id, id) ON DELETE CASCADE
        )
    """)
    for column in ("alarm_id", "ticket_id"):
        op.execute(f"""
            CREATE INDEX investigations_organisation_id_{column}_idx
            ON investigations (organisation_id, {column})
        """)
    op.execute("CREATE INDEX investigations_made_by_idx ON investigations (made_by)")
    op.execute("GRANT SELECT, INSERT, DELETE ON investigations TO chargeweave_app")
    op.execute("ALTER TABLE investigations ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON investigations
        USING (organisation_id = (SELECT asking_organisation()))
    """)


def downgrade() -> None:
    op.execute("DROP TABLE investigations")
