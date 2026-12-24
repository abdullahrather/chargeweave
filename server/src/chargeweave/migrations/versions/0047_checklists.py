"""Checklists: what has to be checked, and what was found on each ticket."""

from alembic import op

revision = "0047"
down_revision = "0046"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE checklists (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            steps jsonb NOT NULL,
            UNIQUE (organisation_id, name)
        )
    """)
    # A ticket has a copy, so what was checked stays as it was when the checklist changes.
    op.execute("""
        CREATE TABLE ticket_checklists (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            ticket_id uuid NOT NULL,
            name text NOT NULL,
            UNIQUE (organisation_id, id),
            UNIQUE (organisation_id, ticket_id, name),
            FOREIGN KEY (organisation_id, ticket_id)
                REFERENCES tickets (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE TABLE ticket_steps (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            checklist_id uuid NOT NULL,
            position integer NOT NULL,
            text text NOT NULL,
            answer text NOT NULL,
            unit text,
            required boolean NOT NULL,
            value jsonb,
            answered_at timestamptz,
            answered_by uuid REFERENCES users ON DELETE SET NULL,
            UNIQUE (organisation_id, checklist_id, position),
            CONSTRAINT ticket_steps_answered_check
                CHECK ((value IS NULL) = (answered_at IS NULL)),
            FOREIGN KEY (organisation_id, checklist_id)
                REFERENCES ticket_checklists (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON ticket_steps (answered_by)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON checklists TO chargeweave_app")
    op.execute("GRANT SELECT, INSERT, DELETE ON ticket_checklists TO chargeweave_app")
    # What was asked stays as it was. Only the answer changes.
    op.execute("GRANT SELECT, INSERT ON ticket_steps TO chargeweave_app")
    op.execute("GRANT UPDATE (value, answered_at, answered_by) ON ticket_steps TO chargeweave_app")
    for table in ("checklists", "ticket_checklists", "ticket_steps"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)


def downgrade() -> None:
    op.execute("DROP TABLE ticket_steps")
    op.execute("DROP TABLE ticket_checklists")
    op.execute("DROP TABLE checklists")
