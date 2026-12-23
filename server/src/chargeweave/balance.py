"""Runs load management: `python -m chargeweave.balance`.

Apart from the API, because looking at thousands of sites again and again keeps a process busy.
Several can run, for when one is gone: only one at a time looks at a site.
"""

import asyncio
import contextlib
import logging
import signal

from sqlalchemy.ext.asyncio import async_sessionmaker

from chargeweave import balancing, changes
from chargeweave.config import Settings
from chargeweave.database import connect
from chargeweave.notifications import listen
from chargeweave.tenancy import check_isolation


async def balance(settings: Settings, stop: asyncio.Event) -> None:
    engine = connect(str(settings.database_url))
    try:
        await check_isolation(engine)
        balancer = balancing.Balancer(async_sessionmaker(engine, expire_on_commit=False))
        hearing = {
            changes.CHANNEL: balancer.hear_of_stations,
            balancing.CHANNEL: balancer.hear_of_site,
        }
        working = [
            asyncio.create_task(listen(str(settings.database_url), hearing, asyncio.Event())),
            asyncio.create_task(balancer.run()),
        ]
        await stop.wait()
        for task in working:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
    finally:
        await engine.dispose()


async def main() -> None:
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    await balance(Settings(), stop)  # type: ignore[call-arg]  # filled from the environment


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    asyncio.run(main())
