"""Builds the API server: `uvicorn --factory chargeweave.app:create_app`."""

import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker

from chargeweave import (
    accounts,
    alarms,
    balancing,
    bulk,
    cards,
    changes,
    charging,
    circuits,
    commands,
    gateways,
    health,
    inventory,
    messages,
    organisations,
    power,
    search,
)
from chargeweave.background import Background, clean_up_hourly
from chargeweave.config import Settings
from chargeweave.database import connect
from chargeweave.mail import Mailer, SmtpMailer
from chargeweave.notifications import listen
from chargeweave.problems import Problem, answer_invalid, answer_problem
from chargeweave.tenancy import check_isolation


def create_app(settings: Settings | None = None, mailer: Mailer | None = None) -> FastAPI:
    settings = settings or Settings()  # type: ignore[call-arg]  # filled from the environment
    engine = connect(str(settings.database_url))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    background = Background()
    followed = changes.Changes()
    mailer = mailer or SmtpMailer(settings)
    balancer = balancing.Balancer(sessions)
    watch = alarms.Watch(sessions, mailer, str(settings.web_url))

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            await check_isolation(engine)

            def hear_of_changes(names: str) -> None:
                followed.hear(names)
                balancer.hear_of_stations(names)

            hearing = {
                changes.CHANNEL: hear_of_changes,
                balancing.CHANNEL: balancer.hear_of_site,
            }
            working = [
                asyncio.create_task(clean_up_hourly(sessions)),
                asyncio.create_task(watch.run()),
                asyncio.create_task(bulk.Runner(sessions).run()),
                asyncio.create_task(balancer.run()),
                asyncio.create_task(gateways.Lookout(sessions).run()),
                asyncio.create_task(listen(str(settings.database_url), hearing, asyncio.Event())),
            ]
            yield
            for task in working:
                task.cancel()
            await asyncio.gather(*working, return_exceptions=True)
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
    app.state.changes = followed
    app.state.account_mail = accounts.AccountMail(sessions, mailer, background, settings.web_url)
    app.add_exception_handler(Problem, answer_problem)
    app.add_exception_handler(RequestValidationError, answer_invalid)
    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(organisations.router)
    app.include_router(inventory.router)
    app.include_router(circuits.router)
    app.include_router(power.router)
    app.include_router(cards.router)
    app.include_router(charging.router)
    app.include_router(commands.router)
    app.include_router(messages.router)
    app.include_router(changes.router)
    app.include_router(alarms.router)
    app.include_router(bulk.router)
    app.include_router(search.router)
    return app
