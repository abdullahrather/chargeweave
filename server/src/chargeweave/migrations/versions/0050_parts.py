"""Spare parts: which there are, where they are, and every movement."""

from alembic import op

revision = "0050"
down_revision = "0049"


def upgrade() -> None:
    # What is gone stays, because movements tell of it. Its name can be used again.
    op.execute("""
        CREATE TABLE parts (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            number text,
            few integer CHECK (few >= 0),
            gone_at timestamptz,
            UNIQUE (organisation_id, id)
        )
    """)
    op.execute("""
        CREATE TABLE part_places (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            gone_at timestamptz,
            UNIQUE (organisation_id, id)
        )
    """)
    for table in ("parts", "part_places"):
        op.execute(
            f"CREATE UNIQUE INDEX {table}_name_idx ON {table} (organisation_id, name)"
            " WHERE gone_at IS NULL"
        )
    # How many there are is the sum of these. Whoever sends one makes its id, so that it can be
    # sent again. What a move takes from its place, it adds to the other one.
    op.execute("""
        CREATE TABLE part_movements (
            organisation_id uuid NOT NULL,
            id uuid NOT NULL,
            at timestamptz NOT NULL DEFAULT now(),
            by_id uuid REFERENCES users ON DELETE SET NULL,
            kind text NOT NULL,
            part_id uuid NOT NULL,
            place_id uuid NOT NULL,
            change integer NOT NULL,
            to_place_id uuid,
            ticket_id uuid,
            undoes uuid,
            note text,
            PRIMARY KEY (organisation_id, id),
            UNIQUE (organisation_id, undoes),
            CONSTRAINT part_movements_kind_check CHECK (
                CASE kind
                    WHEN 'arrived' THEN change > 0
                    WHEN 'removed' THEN change < 0
                    WHEN 'counted' THEN true
                    WHEN 'moved' THEN change < 0
                    WHEN 'used' THEN change < 0
                    WHEN 'returned' THEN change > 0
                    ELSE false
                END
                AND (kind = 'moved') = (to_place_id IS NOT NULL)
                AND (kind = 'returned') = (undoes IS NOT NULL)
                AND to_place_id IS DISTINCT FROM place_id
            ),
            FOREIGN KEY (organisation_id, part_id)
                REFERENCES parts (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, place_id)
                REFERENCES part_places (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, to_place_id)
                REFERENCES part_places (organisation_id, id) ON DELETE CASCADE,
            FOREIGN KEY (organisation_id, ticket_id)
                REFERENCES tickets (organisation_id, id) ON DELETE SET NULL (ticket_id),
            FOREIGN KEY (organisation_id, undoes)
                REFERENCES part_movements (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON part_movements (organisation_id, part_id, at)")
    op.execute("CREATE INDEX ON part_movements (organisation_id, place_id)")
    op.execute("CREATE INDEX ON part_movements (organisation_id, to_place_id)")
    op.execute("CREATE INDEX ON part_movements (organisation_id, ticket_id)")
    op.execute("CREATE INDEX ON part_movements (by_id)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON parts, part_places TO chargeweave_app")
    # What has moved can't be changed. A mistake is put right by another movement.
    op.execute("GRANT SELECT, INSERT ON part_movements TO chargeweave_app")
    for table in ("parts", "part_places", "part_movements"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)


def downgrade() -> None:
    op.execute("DROP TABLE part_movements")
    op.execute("DROP TABLE part_places")
    op.execute("DROP TABLE parts")
