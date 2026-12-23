"""Where a site is on the map."""

from alembic import op

revision = "0012"
down_revision = "0011"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE sites
            ADD COLUMN latitude double precision CHECK (latitude BETWEEN -90 AND 90),
            ADD COLUMN longitude double precision CHECK (longitude BETWEEN -180 AND 180),
            ADD CHECK ((latitude IS NULL) = (longitude IS NULL))
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE sites DROP COLUMN latitude, DROP COLUMN longitude")
