"""Has the server give stations new firmware, some of which can't take it, and compares what became
of each of them with what the server says."""

import asyncio
from collections import Counter
from typing import Any, get_args

from chargeweave_simulator.api import Api
from chargeweave_simulator.check import unless_one_fails
from chargeweave_simulator.station import BadUpdate, Settings, Station, Talk

VERSION = "2.0"
# Nothing is really loaded from there.
ADDRESS = f"https://firmware.example.com/simulator-{VERSION}.bin"
# How long all of it may take.
PATIENCE = 600
# A station that starts with its old firmware is only given up on after an hour.
TRIED: tuple[BadUpdate, ...] = tuple(bad for bad in get_args(BadUpdate.__value__) if bad != "old")


async def rollout(
    address: str, api: Api, added: list[dict[str, Any]], versions: list[type[Talk]], *, bad: int
) -> tuple[str, list[str]]:
    """What happened, and what differs. The first `bad` stations can't take the firmware."""
    # A model of its own, so that no other station gets it. OCPP takes 20 characters.
    model = added[0]["identity"].rpartition("-")[0][:20]
    stations = []
    for number, one in enumerate(added):
        version = versions[number % len(versions)]
        trouble = TRIED[number % len(TRIED)] if number < bad else None
        if trouble == "refused":
            version = versions[-1]  # 1.6 can't refuse
        settings = Settings(
            model=model, bad_update=trouble, update_seconds=0.5, heartbeat_seconds=5
        )
        stations.append(Station(one["identity"], settings, version))
    running = [
        asyncio.create_task(station.run(address, one["password"]))
        for station, one in zip(stations, added, strict=True)
    ]
    try:
        async with asyncio.timeout(PATIENCE):
            updates, pauses = await unless_one_fails(_campaign(api, model, len(stations)), running)
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
    return report(stations, pauses), compare(stations, added, updates)


async def _campaign(api: Api, model: str, stations: int) -> tuple[list[dict[str, Any]], int]:
    """What became of each station, and how often failures paused it."""
    while await asyncio.to_thread(api.with_firmware, model) < stations:  # noqa: ASYNC110
        await asyncio.sleep(0.5)
    campaign = await asyncio.to_thread(api.start_campaign, model, VERSION, ADDRESS)
    pauses = 0
    while not campaign["finished_at"]:
        await asyncio.sleep(1)
        campaign = await asyncio.to_thread(api.campaign, campaign["id"])
        if campaign["paused_at"]:
            pauses += 1
            campaign = await asyncio.to_thread(api.go_on, campaign["id"])
    return await asyncio.to_thread(api.updates, campaign["id"]), pauses


def report(stations: list[Station], pauses: int) -> str:
    now = Counter(station.firmware for station in stations)
    return (
        f"{now[VERSION]} of {len(stations)} stations have the new firmware. "
        f"Failures paused the server {pauses} times."
    )


def compare(
    stations: list[Station], added: list[dict[str, Any]], updates: list[dict[str, Any]]
) -> list[str]:
    known = {update["station_id"]: update for update in updates}
    differences = []
    for station, one in zip(stations, added, strict=True):
        theirs = known.get(one["id"], {})
        bad = station.settings.bad_update
        mine = ("failed", bad, "1.0") if bad else ("done", None, VERSION)
        found = tuple(theirs.get(name) for name in ("status", "failure", "firmware_version"))
        if found != mine or station.firmware != mine[2]:
            differences.append(f"{station.identity}: {mine}, but the server says {found}")
    return differences
