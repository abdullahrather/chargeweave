import asyncio
import logging
import signal

from chargeweave import watching
from chargeweave.config import Settings
from chargeweave.gateway.server import gateway


async def main() -> None:
    settings = Settings()  # type: ignore[call-arg]  # filled from the environment
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(name, stop.set)
    async with (
        watching.watched("gateway"),
        gateway(settings, "0.0.0.0", 8401),  # noqa: S104  # it is there to be reached
    ):
        logging.getLogger(__name__).info("charging stations can connect on port 8401")
        await stop.wait()


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
asyncio.run(main())
