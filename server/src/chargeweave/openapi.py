"""Prints the API contract: `python -m chargeweave.openapi > ../api/openapi.json`."""

import json

from pydantic import PostgresDsn

from chargeweave.app import create_app
from chargeweave.config import Settings


def contract() -> str:
    # The address is never used: describing the API doesn't connect to the database.
    settings = Settings(database_url=PostgresDsn("postgresql://localhost/unused"))
    return json.dumps(create_app(settings).openapi(), indent=2, ensure_ascii=False)


if __name__ == "__main__":
    print(contract())
