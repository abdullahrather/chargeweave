"""Alembic runs this; chargeweave.migrate hands it the connection."""

from alembic import context

from chargeweave.models import Base

context.configure(connection=context.config.attributes["connection"], target_metadata=Base.metadata)
context.run_migrations()
