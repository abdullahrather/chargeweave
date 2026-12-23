import os

import pytest


@pytest.fixture
def database_url() -> str:
    """The PostgreSQL that `docker compose up -d postgres` starts, unless CI names another."""
    return os.environ.get(
        "TEST_DATABASE_URL", "postgresql://chargeweave:chargeweave@localhost:5436/chargeweave"
    )
