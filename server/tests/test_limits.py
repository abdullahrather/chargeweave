"""Stations are asked to keep limits, and what they agreed to is known."""

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from chargeweave import gateways
from chargeweave.changes import POWER
from chargeweave.database import Sessions, connect
from chargeweave.limits import Limit, ask
from chargeweave.notifications import listen
from chargeweave.tenancy import enter

from .test_gateway import Charger, Setup, setup

__all__ = ["setup"]

VERSIONS = pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
UNTIL = datetime.now(UTC).replace(microsecond=0) + timedelta(minutes=10)
FALLBACK, NOW = Limit(1, "fallback", 6), Limit(1, "now", 16, UNTIL)


async def in_database(
    setup: Setup, do: Callable[[AsyncSession, UUID, UUID], Awaitable[None]]
) -> None:
    engine = connect(str(setup.settings.database_url))
    organisation, station = UUID(setup.base.split("/")[-1]), UUID(setup.station["id"])
    try:
        async with async_sessionmaker(engine).begin() as db:
            await enter(db, organisation)
            await do(db, organisation, station)
    finally:
        await engine.dispose()


async def want(setup: Setup, *limits: Limit, forget: bool = False) -> None:
    async def do(db: AsyncSession, organisation: UUID, station: UUID) -> None:
        for limit in limits:
            await ask(db, organisation, station, limit, forget=forget)

    await in_database(setup, do)


def known(setup: Setup) -> dict[str, dict[str, Any]]:
    """What the database says of the limits, without what is empty."""
    with setup.owner.connect() as db:
        rows = db.execute(text("SELECT * FROM charging_limits ORDER BY evse, kind")).mappings()
        return {
            f"{row['evse']} {row['kind']}": {
                name: value
                for name, value in row.items()
                if value is not None
                and name not in {"organisation_id", "station_id", "evse", "kind"}
                and name not in {"asked_at", "answered_at", "turned_at"}
            }
            for row in rows
        }


async def settled(setup: Setup, expected: dict[str, dict[str, Any]]) -> None:
    async with asyncio.timeout(5):
        while (found := known(setup)) != expected:
            await asyncio.sleep(0.02)
            assert found is not None


async def heard(
    charger: Charger,
    answer: Any = "Accepted",
    units: str | None = "A",
    meanwhile: Awaitable[None] | None = None,
) -> dict[str, Any]:
    """The next limit the station is asked for, in the words of both versions."""
    while True:
        _, unique_id, action, payload = json.loads(await asyncio.wait_for(charger.socket.recv(), 5))
        if action == "GetConfiguration":
            [name] = payload["key"]
            assert name == "ChargingScheduleAllowedChargingRateUnit"
            value = {"A": "Current,Power", "W": "Power"}.get(units or "")
            entry = {"key": name, "readonly": True, "value": value}
            reply = {"configurationKey": [entry]} if value else {"unknownKey": [name]}
            await charger.socket.send(json.dumps([3, unique_id, reply]))
        elif action == "GetVariables":
            [asked] = payload["getVariableData"]
            assert asked["variable"]["name"] == "RateUnit"
            found = {
                "attributeStatus": "Accepted",
                "attributeValue": {"A": "A,W"}.get(units or "", units),
            }
            entry = asked | (found if units else {"attributeStatus": "UnknownVariable"})
            await charger.socket.send(json.dumps([3, unique_id, {"getVariableResult": [entry]}]))
        else:
            break
    if meanwhile:
        await meanwhile
    if isinstance(answer, str):
        await charger.socket.send(json.dumps([3, unique_id, {"status": answer}]))
    elif answer:
        await charger.socket.send(json.dumps([4, unique_id, *answer]))
    if action == "ClearChargingProfile":
        return {"clear": payload.get("id") or payload["chargingProfileId"]}
    assert action == "SetChargingProfile"
    profile = payload.get("csChargingProfiles") or payload["chargingProfile"]
    schedule = profile["chargingSchedule"]
    [schedule] = schedule if isinstance(schedule, list) else [schedule]
    assert profile["chargingProfilePurpose"] == "TxDefaultProfile"
    assert datetime.fromisoformat(schedule["startSchedule"]) < datetime.now(UTC)
    [period] = schedule["chargingSchedulePeriod"]
    assert period["startPeriod"] == 0
    until = profile.get("validTo")
    return {
        "evse": payload.get("connectorId") or payload["evseId"],
        "id": profile.get("chargingProfileId") or profile["id"],
        "level": profile["stackLevel"],
        "limit": (period["limit"], schedule["chargingRateUnit"]),
        "until": until and datetime.fromisoformat(until),
    }


@VERSIONS
def test_a_station_keeps_two_limits(setup: Setup, version: str) -> None:
    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await want(setup, FALLBACK, NOW)
            fallback, now = await heard(charger), await heard(charger)
            assert fallback == {"evse": 1, "id": 2, "level": 0, "limit": (6, "A"), "until": None}
            assert now == {"evse": 1, "id": 3, "level": 1, "limit": (16, "A"), "until": UNTIL}
            agreed: dict[str, dict[str, Any]] = {
                "1 fallback": {"amps": 6},
                "1 now": {"amps": 16, "until": UNTIL},
            }
            await settled(setup, agreed)

        # It may have been restarted, so it hears them again.
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            assert [await heard(charger), await heard(charger)] == [fallback, now]
            await settled(setup, agreed)

            await want(setup, NOW, FALLBACK, forget=True)
            assert [await heard(charger), await heard(charger, "Unknown")] == [
                {"clear": 2},
                {"clear": 3},
            ]
            await settled(setup, {})

    setup.run(scenario)


@VERSIONS
@pytest.mark.parametrize(
    ("answer", "refusal"),
    [("Rejected", "Rejected"), (["NotSupported", "no", {}], "NotSupported")],
)
def test_what_it_refuses_changes_nothing(
    setup: Setup, version: str, answer: Any, refusal: str
) -> None:
    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await want(setup, FALLBACK)
            await heard(charger, answer)
            await settled(setup, {"1 fallback": {"refusal": refusal}})
            await want(setup, FALLBACK)
            await heard(charger)
            await settled(setup, {"1 fallback": {"amps": 6}})
            await want(setup, Limit(1, "fallback", 10))
            await heard(charger, answer)
            await settled(setup, {"1 fallback": {"amps": 6, "refusal": refusal}})

    setup.run(scenario)


def test_what_it_may_have_heard_is_not_forgotten(setup: Setup) -> None:
    """A station that doesn't answer may still go by what it was sent."""

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await want(setup, NOW)
            assert (await heard(charger, answer=None))["limit"] == (16, "A")
            sooner = UNTIL - timedelta(minutes=5)
            await want(setup, Limit(1, "now", 8, sooner))
            await want(setup, Limit(1, "now", 6, sooner))
            in_doubt: dict[str, Any] = {"asked_amps": 6, "asked_until": sooner}
            in_doubt |= {"doubt_amps": 16, "doubt_until": UNTIL}
            await settled(setup, {"1 now": in_doubt})
        # Back again, it gets only the last one, and then there is no doubt left.
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            assert (await heard(charger))["limit"] == (6, "A")
            await settled(setup, {"1 now": {"amps": 6, "until": sooner}})

    setup.run(scenario)


def test_an_answer_counts_for_what_was_sent(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await want(setup, NOW)
            while True:
                _, unique_id, action, _ = json.loads(await asyncio.wait_for(socket.recv(), 5))
                if action == "SetChargingProfile":
                    break
                await socket.send(json.dumps([3, unique_id, {}]))
            # Something else is wanted before the answer is there.
            await want(setup, Limit(1, "now", 6, UNTIL))
            await socket.send(json.dumps([3, unique_id, {"status": "Accepted"}]))
            assert (await heard(charger, answer=None))["limit"] == (6, "A")
            both: dict[str, Any] = {
                "amps": 16,
                "until": UNTIL,
                "asked_amps": 6,
                "asked_until": UNTIL,
            }
            await settled(setup, {"1 now": both})

    setup.run(scenario)


def test_what_has_run_out_is_not_sent(setup: Setup) -> None:
    async def scenario() -> None:
        await want(setup, Limit(1, "now", 32, datetime.now(UTC) - timedelta(seconds=1)))
        await want(setup, Limit(2, "fallback", 6))
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            assert (await heard(charger))["evse"] == 2

    setup.run(scenario)


@VERSIONS
@pytest.mark.parametrize(
    ("units", "phases", "limit"),
    [
        ("W", "L1L2L3", (11040, "W")),
        ("W", "L2", (3680, "W")),
        ("A", "L2", (16, "A")),
        (None, "L1L2L3", (16, "A")),
    ],
)
def test_a_station_may_take_watts_only(
    setup: Setup, version: str, units: str | None, phases: str, limit: tuple[int, str]
) -> None:
    circuits = f"{setup.base}/sites/{setup.station['site_id']}/circuits"
    main = setup.api.post(circuits, 201, setup.token, name="Main", amps=63)["id"]
    wiring = {"circuit_id": main, "amps": 32, "phases": phases}
    status, _ = setup.api.call(
        "PUT",
        f"{setup.base}/stations/{setup.station['id']}/wiring",
        {"wiring": wiring},
        setup.token,
    )
    assert status == 200

    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await want(setup, NOW)
            assert (await heard(charger, units=units))["limit"] == limit

    setup.run(scenario)


def test_it_sends_what_it_is_asked_for_last_and_less_before_more(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await want(setup, FALLBACK, NOW, Limit(2, "fallback", 6), Limit(2, "now", 16, UNTIL))
            for _ in range(4):
                await heard(charger)

            await want(setup, Limit(1, "fallback", 8), Limit(2, "now", 32, UNTIL))
            changed = want(setup, Limit(1, "now", 20, UNTIL), Limit(2, "now", 10, UNTIL))
            sent = [await heard(charger, meanwhile=changed)]
            sent += [await heard(charger), await heard(charger)]
            assert [(one["evse"], one["limit"][0]) for one in sent] == [(1, 8), (2, 10), (1, 20)]

            # The car goes by the one for now, so it takes less at once.
            await want(setup, Limit(1, "fallback", 7), Limit(1, "now", 9, UNTIL))
            assert [(await heard(charger))["limit"][0] for _ in range(2)] == [9, 7]

    setup.run(scenario)


@contextlib.asynccontextmanager
async def told_about_power(setup: Setup) -> AsyncIterator[Callable[[], Awaitable[bool]]]:
    """Whether load management has heard of the station since it was last asked."""
    heard: list[str] = []
    ready = asyncio.Event()
    channels = {POWER: heard.append}
    listening = asyncio.create_task(listen(str(setup.settings.database_url), channels, ready))
    await ready.wait()

    async def told() -> bool:
        await asyncio.sleep(1.2)  # they are announced once a second at most
        found = bool(heard)
        heard.clear()
        return found

    try:
        yield told
    finally:
        listening.cancel()


def test_load_management_hears_what_makes_room_for_other_cars(setup: Setup) -> None:
    async def scenario() -> None:
        async with told_about_power(setup) as told:
            async with setup.connect() as socket:
                charger = Charger(socket)
                await charger.call("Heartbeat", {})
                assert await told(), "it is here"

                async def told_after(limit: Limit, answer: str = "Accepted") -> bool:
                    await want(setup, limit)
                    await heard(charger, answer)
                    return await told()

                later = UNTIL + timedelta(minutes=5)
                assert await told_after(FALLBACK)
                assert await told_after(NOW)
                assert not await told_after(Limit(1, "now", 16, later)), "only renewed"
                assert not await told_after(Limit(1, "now", 20, later)), "it took room"
                assert await told_after(Limit(1, "now", 10, later))
                assert await told_after(Limit(1, "now", 12, later), "Rejected")
            assert await told(), "it is gone"

    setup.run(scenario)


def test_load_management_hears_when_a_gateway_is_gone(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gateways, "PATIENCE", 0.2)

    async def look(sessions: Sessions) -> None:
        lookout = gateways.Lookout(sessions)
        await lookout.look()
        await asyncio.sleep(0.3)
        await lookout.look()

    async def scenario() -> None:
        async with told_about_power(setup) as told, setup.connect() as socket:
            await Charger(socket).call("Heartbeat", {})
            assert await told()
            assert not await told()
            await asyncio.to_thread(setup.api.in_server, look)
            assert await told()

    setup.run(scenario)
