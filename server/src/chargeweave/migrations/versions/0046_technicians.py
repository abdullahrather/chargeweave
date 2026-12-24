"""Technicians: a role for those who work at the stations and need nothing about money."""

from alembic import op

revision = "0046"
down_revision = "0045"

_TABLES = ("memberships", "invitations")


def upgrade() -> None:
    for table in _TABLES:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {table}_role_check")
        op.execute(f"""
            ALTER TABLE {table} ADD CONSTRAINT {table}_role_check
            CHECK (role IN ('owner', 'operator', 'technician', 'viewer'))
        """)


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"UPDATE {table} SET role = 'viewer' WHERE role = 'technician'")  # noqa: S608
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {table}_role_check")
        op.execute(f"""
            ALTER TABLE {table} ADD CONSTRAINT {table}_role_check
            CHECK (role IN ('owner', 'operator', 'viewer'))
        """)
