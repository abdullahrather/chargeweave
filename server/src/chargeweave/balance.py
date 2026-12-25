"""Runs load management: `python -m chargeweave.balance`.

Apart from the API, because looking at thousands of sites again and again keeps a process busy.
Several can run, for when one is gone: only one at a time looks at a site.
"""

import asyncio

from chargeweave import balancing, changes
from chargeweave.config import Settings
from chargeweave.database import Sessions
from chargeweave.process import Work, run, work_until


async def balance(settings: Settings, stop: asyncio.Event) -> None:
    def make(sessions: Sessions) -> Work:
        balancer = balancing.Balancer(sessions)
        hearing = {
            changes.POWER: balancer.hear_of_stations,
            changes.SITES: balancer.hear_of_site,
        }
        return hearing, balancer.run()

    await work_until(stop, settings, make)


if __name__ == "__main__":
    run("balancer", balance)
