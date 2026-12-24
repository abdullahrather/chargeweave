"""Has the server give stations new firmware, some of which can't take it, and compares what became
of each of them with what the server says. The update makes them forget their settings, which the
server has to notice and set back."""

import asyncio
from collections import Counter
from typing import Any, get_args

from chargeweave_simulator.api import Api
from chargeweave_simulator.check import unless_one_fails
from chargeweave_simulator.station import CONFIGURATION, BadUpdate, Settings, Station, Talk
from chargeweave_simulator.v201 import CONFIGURATION as NAMES_201

VERSION = "2.0"
# Nothing is really loaded from there.
ADDRESS = f"https://firmware.example.com/simulator-{VERSION}.bin"
# How long all of it may take.
PATIENCE = 600
# And until the server knows the settings of all stations.
SETTINGS_PATIENCE = 60
# A station that starts with its old firmware is only given up on after an hour.
TRIED: tuple[BadUpdate, ...] = tuple(bad for bad in get_args(BadUpdate.__value__) if bad != "old")

# What the settings of all stations should be, by the name in OCPP 1.6.
WANTED = {"HeartbeatInterval": "120", "MeterValueSampleInterval": "30"}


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
            updates, pauses, wrong = await unless_one_fails(
                _all(api, model, stations, added), running
            )
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)
    return report(stations, pauses), compare(stations, added, updates) + wrong


async def _all(
    api: Api, model: str, stations: list[Station], added: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], int, list[str]]:
    """What became of each station, how often failures paused it, and wrong settings."""
    while await asyncio.to_thread(api.with_firmware, model) < len(stations):  # noqa: ASYNC110
        await asyncio.sleep(0.5)
    wanted = WANTED | {".".join(name): WANTED[ours] for name, ours in NAMES_201.items()}
    await asyncio.to_thread(api.want_settings, model, wanted)
    wrong = await _settled(api, model, stations, added, different=len(stations))
    await asyncio.to_thread(api.set_back, model)
    wrong += await _settled(api, model, stations, added, different=0)
    updates, pauses = await _campaign(api, model)
    updated = sum(station.firmware == VERSION for station in stations)
    wrong += await _settled(api, model, stations, added, different=updated)
    if updated:
        await asyncio.to_thread(api.set_back, model)
        wrong += await _settled(api, model, stations, added, different=0)
    return updates, pauses, wrong


async def _settled(
    api: Api, model: str, stations: list[Station], added: list[dict[str, Any]], *, different: int
) -> list[str]:
    """Waits until the server knows that so many stations have other settings than they should,
    and compares what it says of each. If it takes too long, that is one of the differences."""
    want = different * len(WANTED)
    for _ in range(SETTINGS_PATIENCE):
        counts = await asyncio.to_thread(api.model_settings, model)
        found = sum(one["different"] for one in counts)
        if found == want and not any(one["not_read"] for one in counts):
            break
        await asyncio.sleep(1)
    else:
        return [f"{want} settings are different, but the server says {found}"]
    said = [await asyncio.to_thread(api.station_settings, one["id"]) for one in added]
    actually = sum(station.configuration != WANTED for station in stations)
    return compare_settings(stations, said) + (
        [f"{actually} stations have other settings, not {different}"]
        if actually != different
        else []
    )


async def _campaign(api: Api, model: str) -> tuple[list[dict[str, Any]], int]:
    """What became of each station, and how often failures paused it."""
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


def compare_settings(stations: list[Station], said: list[dict[str, str | None]]) -> list[str]:
    """What the server says of the settings against what they are."""
    differences = []
    for station, theirs in zip(stations, said, strict=True):
        names = {name: name for name in CONFIGURATION}
        if not station.is_16:
            names = {".".join(name): ours for name, ours in NAMES_201.items()}
        mine = {name: station.configuration[ours] for name, ours in names.items()}
        if theirs != mine:
            differences.append(f"{station.identity}: {mine}, but the server says {theirs}")
    return differences
