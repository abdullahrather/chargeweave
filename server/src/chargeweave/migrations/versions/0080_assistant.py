"""Questions to the assistant."""

from alembic import op

revision = "0080"
down_revision = "0079"


def upgrade() -> None:
    op.execute("ALTER TABLE organisations ADD assistant boolean NOT NULL DEFAULT false")
    op.execute("""
        CREATE TABLE conversations (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            user_id uuid NOT NULL,
            title text NOT NULL,
            -- Which model, instructions and lookups it began with.
            setup text NOT NULL,
            -- For the model. Not jsonb, which would sort it: it has to go back as it came.
            messages json NOT NULL,
            changed_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, id),
            FOREIGN KEY (organisation_id, user_id) REFERENCES memberships ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX conversations_organisation_id_user_id_changed_at_idx
        ON conversations (organisation_id, user_id, changed_at)
    """)
    op.execute("CREATE INDEX conversations_changed_at_idx ON conversations (changed_at)")
    op.execute("""
        CREATE TABLE questions (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            conversation_id uuid NOT NULL,
            question text NOT NULL,
            answer text NOT NULL,
            lookups jsonb NOT NULL,
            model text NOT NULL,
            input_tokens integer NOT NULL,
            output_tokens integer NOT NULL,
            asked_at timestamptz NOT NULL,
            FOREIGN KEY (organisation_id, conversation_id)
                REFERENCES conversations (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        CREATE INDEX questions_organisation_id_conversation_id_id_idx
        ON questions (organisation_id, conversation_id, id)
    """)
    for table in ("conversations", "questions"):
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO chargeweave_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    # Not even owners read what others asked.
    op.execute("""
        CREATE POLICY same_person ON conversations
        USING (organisation_id = (SELECT asking_organisation())
               AND user_id = (SELECT asking_user()))
    """)
    op.execute("""
        CREATE POLICY same_person ON questions
        USING (organisation_id = (SELECT asking_organisation())
               AND conversation_id IN (SELECT id FROM conversations))
    """)
    op.execute("""
        CREATE FUNCTION delete_old_conversations() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            DELETE FROM public.conversations WHERE changed_at < now() - interval '90 days';
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION delete_old_conversations FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION delete_old_conversations TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION delete_old_conversations")
    op.execute("DROP TABLE questions, conversations")
    op.execute("ALTER TABLE organisations DROP assistant")
