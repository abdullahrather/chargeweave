"""Builds the API server: `uvicorn --factory chargeweave.app:create_app`."""

import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker

from chargeweave import (
    accounts,
    cards,
    charging,
    commands,
    health,
    inventory,
    messages,
    organisations,
)
from chargeweave.background import Background, clean_up_hourly
from chargeweave.config import Settings
from chargeweave.database import connect
from chargeweave.mail import Mailer, SmtpMailer
from chargeweave.problems import Problem, answer_invalid, answer_problem
from chargeweave.tenancy import check_isolation


def create_app(settings: Settings | None = None, mailer: Mailer | None = None) -> FastAPI:
    settings = settings or Settings()  # type: ignore[call-arg]  # filled from the environment
    engine = connect(str(settings.database_url))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    background = Background()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            await check_isolation(engine)
            cleaning = asyncio.create_task(clean_up_hourly(sessions))
            yield
            cleaning.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await cleaning
            await background.finish()
        finally:
            await engine.dispose()

    app = FastAPI(
        title="Chargeweave API",
        version="0.1.0",
        description="The API behind Chargeweave's control room.",
        license_info={"name": "AGPL-3.0", "identifier": "AGPL-3.0-only"},
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.sessions = sessions
    app.state.background = background
    app.state.account_mail = accounts.AccountMail(
        sessions, mailer or SmtpMailer(settings), background, settings.web_url
    )
    app.add_exception_handler(Problem, answer_problem)
    app.add_exception_handler(RequestValidationError, answer_invalid)
    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(organisations.router)
    app.include_router(inventory.router)
    app.include_router(cards.router)
    app.include_router(charging.router)
    app.include_router(commands.router)
    app.include_router(messages.router)
    return app
