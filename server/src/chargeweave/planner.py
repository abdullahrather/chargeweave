"""Lets cars wait for cheap electricity: `python -m chargeweave.planner`.

A process of its own, because working out a plan can keep it busy for seconds. Without it, cars
charge at once.
"""

import asyncio

from chargeweave import changes, waiting
from chargeweave.config import Settings
from chargeweave.database import Sessions
from chargeweave.process import Work, run, work_until


async def plan(settings: Settings, stop: asyncio.Event) -> None:
    def make(sessions: Sessions) -> Work:
        planner = waiting.Planner(sessions)
        return {changes.PLANS: planner.hear}, planner.run()

    await work_until(stop, settings, make)


if __name__ == "__main__":
    run("planner", plan)
