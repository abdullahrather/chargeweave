"""Builds the API server: `uvicorn --factory chargeweave.app:create_app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from chargeweave import health
from chargeweave.config import Settings
from chargeweave.database import connect


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()  # type: ignore[call-arg]  # filled from the environment
    engine = connect(str(settings.database_url))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(
        title="Chargeweave API",
        version="0.1.0",
        description="The API behind Chargeweave's control room.",
        license_info={"name": "AGPL-3.0", "identifier": "AGPL-3.0-only"},
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.include_router(health.router)
    return app
