"""Find rows by time through their ids.

Revision ID: 0011
Revises: 0010
"""

from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    # The smallest UUID of version 7 that can be made at a moment. An id is also a time, so an index
    # on ids can answer what happened between two moments.
    op.execute("""
        CREATE FUNCTION first_id_at(moment timestamptz) RETURNS uuid
        LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
        RETURN (
            lpad(to_hex(floor(extract(epoch FROM moment) * 1000)::bigint), 12, '0')
            || '70008000000000000000'
        )::uuid
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION first_id_at")
