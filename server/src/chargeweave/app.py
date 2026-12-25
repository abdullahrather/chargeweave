"""Builds the API server: `uvicorn --factory chargeweave.app:create_app`."""

import asyncio
import contextlib
from collections.abc import AsyncIterator

from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import DataError
from sqlalchemy.ext.asyncio import async_sessionmaker

from chargeweave import (
    accounts,
    alarms,
    api_keys,
    batteries,
    branding,
    bulk,
    cards,
    cashier,
    changes,
    charging,
    checklists,
    circuits,
    commands,
    configuration,
    contracts,
    costs,
    firmware,
    forecast,
    gateways,
    growth,
    guests,
    health,
    inventory,
    invoices,
    ledger,
    messages,
    organisation_data,
    organisations,
    parts,
    passkeys,
    payments,
    personal_data,
    plug_and_charge,
    power,
    price_lists,
    prices,
    readiness,
    reconciliation,
    reservations,
    roles,
    scim,
    search,
    settlements,
    sso,
    sso_sign_in,
    tickets,
    uptime,
    usage,
    vehicles,
    watching,
    webhooks,
    what_if,
)
from chargeweave.ai import choose, investigations, questions
from chargeweave.ai.model import Model
from chargeweave.background import Background, clean_up_hourly
from chargeweave.bodies import Bounded
from chargeweave.config import Settings
from chargeweave.database import connect
from chargeweave.deliveries import Sender
from chargeweave.mail import Mailer, SmtpMailer
from chargeweave.notifications import listen
from chargeweave.problems import Problem, answer_invalid, answer_problem, answer_unwritable
from chargeweave.push import Phones
from chargeweave.roaming import (
    abroad,
    elsewhere,
    fetching,
    ocpi,
    orders,
    own_cards,
    partners,
    pull,
    pushing,
    remote,
    their_bills,
    tokens,
)
from chargeweave.roaming.handshake import make_roaming
from chargeweave.roaming.outside import Ask
from chargeweave.roaming.versions import VERSIONS
from chargeweave.stripe import Stripe, over_http
from chargeweave.tenancy import check_isolation


def create_app(
    settings: Settings | None = None,
    mailer: Mailer | None = None,
    ask: Ask | None = None,
    ai: Model | None = None,
) -> FastAPI:
    settings = settings or Settings()  # type: ignore[call-arg]  # filled from the environment
    engine = connect(str(settings.database_url))
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    background = Background()
    followed = changes.Changes()
    mailer = mailer or SmtpMailer(settings)
    stripe_key = settings.stripe_key.get_secret_value()
    stripe = Stripe(over_http(settings.stripe_url, stripe_key)) if stripe_key else None
    phones = (
        Phones.from_file(settings.firebase_credentials) if settings.firebase_credentials else None
    )
    roaming = make_roaming(settings, sessions, ask)
    secrets_key = settings.secrets_key.get_secret_value()
    vault = Fernet(secrets_key) if secrets_key else None
    watch = alarms.Watch(sessions, mailer, str(settings.web_url))

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with watching.watched("api") as measured, working(measured):
            yield

    @contextlib.asynccontextmanager
    async def working(measured: bool) -> AsyncIterator[None]:
        try:
            await check_isolation(engine)

            hearing = {changes.CHANNEL: followed.hear}
            working = [
                asyncio.create_task(clean_up_hourly(sessions)),
                asyncio.create_task(watch.run()),
                asyncio.create_task(bulk.Runner(sessions).run()),
                asyncio.create_task(firmware.Runner(sessions).run()),
                asyncio.create_task(gateways.Lookout(sessions).run()),
                asyncio.create_task(prices.Keeper(sessions).run()),
                asyncio.create_task(costs.Biller(sessions).run()),
                asyncio.create_task(settlements.Settler(sessions).run()),
                asyncio.create_task(listen(str(settings.database_url), hearing, asyncio.Event())),
            ]
            if measured:
                working.append(asyncio.create_task(watching.measure_network(sessions)))
            if stripe:
                working.append(asyncio.create_task(cashier.Cashier(sessions, stripe, phones).run()))
                working.append(asyncio.create_task(reconciliation.Reader(sessions, stripe).run()))
            if vault:
                working.append(asyncio.create_task(Sender(sessions, vault).run()))
            if roaming:
                working.append(asyncio.create_task(pushing.Pusher(sessions, roaming).run()))
                working.append(asyncio.create_task(fetching.Reader(sessions, roaming).run()))
                working.append(asyncio.create_task(remote.Answerer(sessions, roaming).run()))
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
        description="Everything that the control room can do, for programs too.",
        license_info={"name": "AGPL-3.0", "identifier": "AGPL-3.0-only"},
        lifespan=lifespan,
        webhooks=webhooks.messages,
        # It would tell whole addresses. See watching.py.
        telemetry={"tracing": False, "metrics": False, "logs": False},
    )
    app.add_middleware(Bounded)
    app.add_middleware(watching.Watched)
    app.state.engine = engine
    app.state.sessions = sessions
    app.state.background = background
    app.state.changes = followed
    app.state.stripe = stripe
    app.state.phones = phones
    app.state.roaming = roaming
    app.state.vault = vault
    app.state.ai = ai or choose.model_of(settings)
    app.state.ai_questions_a_day = settings.ai_questions_a_day
    app.state.lookups = None
    app.state.private_providers = settings.sso_private_providers
    app.state.look_up = sso.look_up
    app.state.scim_url = settings.scim_url.rstrip("/")
    app.state.web_url = str(settings.web_url)
    app.state.mailer = mailer
    app.state.stripe_webhook_secret = settings.stripe_webhook_secret.get_secret_value()
    app.state.account_mail = accounts.AccountMail(sessions, mailer, background, settings.web_url)
    app.add_exception_handler(Problem, answer_problem)
    app.add_exception_handler(RequestValidationError, answer_invalid)
    app.add_exception_handler(DataError, answer_unwritable)
    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(passkeys.router)
    app.include_router(personal_data.router)
    app.include_router(sso_sign_in.router)
    app.include_router(organisations.router)
    app.include_router(organisation_data.router)
    app.include_router(branding.router)
    app.include_router(branding.public)
    app.include_router(roles.router)
    app.include_router(api_keys.router)
    app.include_router(webhooks.router)
    app.include_router(sso.router)
    app.include_router(scim.router)
    app.include_router(inventory.router)
    app.include_router(plug_and_charge.router)
    app.include_router(contracts.router)
    app.include_router(circuits.router)
    app.include_router(batteries.router)
    app.include_router(power.router)
    app.include_router(what_if.router)
    app.include_router(prices.router)
    app.include_router(price_lists.router)
    app.include_router(cards.router)
    app.include_router(vehicles.router)
    app.include_router(readiness.router)
    app.include_router(charging.router)
    app.include_router(costs.router)
    app.include_router(ledger.router)
    app.include_router(payments.router)
    app.include_router(reconciliation.router)
    app.include_router(invoices.router)
    app.include_router(settlements.router)
    app.include_router(guests.router)
    app.include_router(commands.router)
    app.include_router(reservations.router)
    app.include_router(messages.router)
    app.include_router(changes.router)
    app.include_router(alarms.router)
    app.include_router(checklists.router)
    app.include_router(parts.router)
    app.include_router(tickets.router)
    app.include_router(bulk.router)
    app.include_router(firmware.router)
    app.include_router(configuration.router)
    app.include_router(uptime.router)
    app.include_router(usage.router)
    app.include_router(forecast.router)
    app.include_router(growth.router)
    app.include_router(questions.router)
    app.include_router(investigations.router)
    app.include_router(partners.router)
    app.include_router(orders.router)
    app.include_router(abroad.router)
    app.include_router(ocpi.start, prefix=ocpi.PREFIX)
    for version in VERSIONS:
        for spoken_with_partners in (
            ocpi.router,
            pull.router,
            tokens.router,
            own_cards.router,
            elsewhere.router,
            their_bills.router,
            orders.for_partners,
            remote.router,
        ):
            app.include_router(spoken_with_partners, prefix=f"{ocpi.PREFIX}/{version}")
    app.include_router(search.router)
    return app
