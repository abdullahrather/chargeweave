"""A process beside the API that works until it is stopped."""

import asyncio
import contextlib
import logging
import signal
from collections.abc import Awaitable, Callable, Coroutine, Mapping
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker

from chargeweave import watching
from chargeweave.config import Settings
from chargeweave.database import Sessions, connect
from chargeweave.notifications import listen
from chargeweave.tenancy import check_isolation

# What it hears on each channel, and what it does all the time.
type Work = tuple[Mapping[str, Callable[[str], None]], Coroutine[Any, Any, None]]


async def work_until(
    stop: asyncio.Event, settings: Settings, make: Callable[[Sessions], Work]
) -> None:
    engine = connect(str(settings.database_url))
    try:
        await check_isolation(engine)
        hearing, work = make(async_sessionmaker(engine, expire_on_commit=False))
        working = [
            asyncio.create_task(listen(str(settings.database_url), hearing, asyncio.Event())),
            asyncio.create_task(work),
        ]
        await stop.wait()
        for task in working:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
    finally:
        await engine.dispose()


def run(name: str, process: Callable[[Settings, asyncio.Event], Awaitable[None]]) -> None:
    """Runs it with the settings from the environment until the system wants it to stop."""

    async def main() -> None:
        stop = asyncio.Event()
        for number in (signal.SIGINT, signal.SIGTERM):
            asyncio.get_running_loop().add_signal_handler(number, stop.set)
        async with watching.watched(name):
            await process(Settings(), stop)  # type: ignore[call-arg]  # filled from the environment

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    asyncio.run(main())
