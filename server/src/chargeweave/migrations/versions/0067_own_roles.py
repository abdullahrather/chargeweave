"""Roles that an organisation makes itself, next to the four that everybody has."""

from alembic import op

revision = "0067"
down_revision = "0066"

_TABLES = ("memberships", "invitations")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE own_roles (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            permissions text[] NOT NULL,
            UNIQUE (organisation_id, id)
        )
    """)
    op.execute("CREATE UNIQUE INDEX own_roles_name_idx ON own_roles (organisation_id, lower(name))")
    for table in _TABLES:
        # A role that somebody has can't be deleted.
        op.execute(f"""
            ALTER TABLE {table}
                ADD COLUMN own_role_id uuid,
                ADD FOREIGN KEY (organisation_id, own_role_id)
                    REFERENCES own_roles (organisation_id, id),
                DROP CONSTRAINT {table}_role_check,
                ADD CONSTRAINT {table}_role_check
                    CHECK (role IN ('owner', 'operator', 'technician', 'viewer', 'own')),
                ADD CONSTRAINT {table}_own_role_check
                    CHECK ((role = 'own') = (own_role_id IS NOT NULL))
        """)
        op.execute(f"CREATE INDEX ON {table} (organisation_id, own_role_id)")

    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON own_roles TO chargeweave_app")
    op.execute("ALTER TABLE own_roles ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON own_roles
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # What people may do is known before they choose an organisation.
    op.execute("""
        CREATE POLICY of_mine ON own_roles FOR SELECT
        USING (id IN (SELECT own_role_id FROM memberships
                      WHERE user_id = (SELECT asking_user())))
    """)


def downgrade() -> None:
    for table in _TABLES:
        # The role with the least rights that there was.
        op.execute(f"""
            ALTER TABLE {table}
                DROP CONSTRAINT {table}_own_role_check,
                DROP CONSTRAINT {table}_role_check
        """)
        op.execute(f"UPDATE {table} SET role = 'viewer' WHERE role = 'own'")  # noqa: S608
        op.execute(f"""
            ALTER TABLE {table} ADD CONSTRAINT {table}_role_check
                CHECK (role IN ('owner', 'operator', 'technician', 'viewer'))
        """)
    op.execute("DROP POLICY of_mine ON own_roles")
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} DROP COLUMN own_role_id")
    op.execute("DROP TABLE own_roles")
