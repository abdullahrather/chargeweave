"""What goes wrong with real stations: the network, the clock, and cards nobody can check."""

import asyncio
import contextlib
import json
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from chargeweave_simulator import station as module
from chargeweave_simulator.car import MODELS, Car
from chargeweave_simulator.check import compare
from chargeweave_simulator.clock import Clock
from chargeweave_simulator.station import Point, Reading, Session, Settings, Span, Station, Talk
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201
from tests.server import running


def off(clock: Clock) -> float:
    return (clock.now() - datetime.now(UTC)).total_seconds()


def test_a_wrong_clock_is_set_by_the_server() -> None:
    clock = Clock(seconds_off=90)
    assert off(clock) == pytest.approx(90, abs=0.1)
    clock.set((datetime.now(UTC) + timedelta(seconds=89.5)).isoformat())
    assert clock.corrections == 0
    clock.set(datetime.now(UTC).isoformat().replace("+00:00", "Z"))
    assert off(clock) == pytest.approx(0, abs=0.1)
    assert clock.corrections == 1


LIST_16: list[tuple[str, dict[str, Any]]] = [
    ("GetConfiguration", {"key": ["LocalAuthListEnabled", "SendLocalListMaxLength", "Nonsense"]}),
    ("ChangeConfiguration", {"key": "LocalAuthListEnabled", "value": "true"}),
    (
        "SendLocalList",
        {
            "listVersion": 1,
            "updateType": "Full",
            "localAuthorizationList": [
                {"idTag": "04a1", "idTagInfo": {"status": "Accepted"}},
                {"idTag": "04B2", "idTagInfo": {"status": "Blocked"}},
                {
                    "idTag": "04C3",
                    "idTagInfo": {"status": "Accepted", "expiryDate": "2020-01-01T00:00:00Z"},
                },
            ],
        },
    ),
]
ENABLED = {"component": {"name": "LocalAuthListCtrlr"}, "variable": {"name": "Enabled"}}
LIST_201: list[tuple[str, dict[str, Any]]] = [
    ("GetVariables", {"getVariableData": [ENABLED]}),
    ("SetVariables", {"setVariableData": [ENABLED | {"attributeValue": "true"}]}),
    (
        "SendLocalList",
        {
            "versionNumber": 1,
            "updateType": "Full",
            "localAuthorizationList": [
                {
                    "idToken": {"idToken": "04A1", "type": "ISO14443"},
                    "idTokenInfo": {"status": "Accepted"},
                }
            ],
        },
    ),
]


@pytest.mark.parametrize(("version", "messages"), [(Talk16, LIST_16), (Talk201, LIST_201)])
def test_without_a_connection_only_listed_cards_charge(
    version: type[Talk], messages: list[tuple[str, dict[str, Any]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        async with running(version.subprotocol) as server:
            station = Station("CW-1", Settings(meter_seconds=0.02), version)
            task = asyncio.create_task(station.run(server.address, "secret"))
            await server.heard("BootNotification")
            answers = [await server.tell(action, **payload) for action, payload in messages]
            assert '"false"' in json.dumps(answers[0])
            assert "Accepted" in json.dumps(answers[1])
            assert answers[2]["status"] == "Accepted"

            outage = asyncio.create_task(station.lose_connection(0.3))
            await asyncio.sleep(0.1)
            station.plug_in(1, Car(MODELS[1], soc=50))
            for card in ("04B2", "04C3", "04D4"):
                assert not await station.hold_card(1, card)
            assert await station.hold_card(1, "04A1")
            await outage
            # Now the server hears of it.
            if version is Talk16:
                assert (await server.heard("StartTransaction"))["idTag"] == "04A1"
            else:
                started = await server.heard("TransactionEvent")
                assert (started["offline"], started["seqNo"]) == (True, 0)
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    monkeypatch.setattr(module, "FIRST_WAIT", 0.01)
    asyncio.run(scenario())


def test_a_lost_answer_repeats_the_same_message() -> None:
    async def scenario() -> None:
        async with running("ocpp2.0.1") as server:
            station = Station("CW-1", Settings(lost_answers=1), Talk201)
            task = asyncio.create_task(station.run(server.address, "secret"))
            station.plug_in(1, Car(MODELS[1], soc=50))
            station.start(1, "04A1")
            assert await server.heard("TransactionEvent") == await server.heard("TransactionEvent")
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    asyncio.run(scenario())


def test_the_comparison_finds_what_differs() -> None:
    ten = datetime(2026, 12, 23, 10, tzinfo=UTC)
    first = Reading(ten, 1000, 0, (0.0,), 50.0, "charging", 0, offline=False)
    session = Session(Point(1), "SIM-1", stop_reason="Remote")
    session.readings = [
        first,
        replace(first, at=ten + timedelta(minutes=5), energy_wh=1900, power_w=11_000),
    ]
    row: dict[str, Any] = {
        "id": "1",
        "evse": 1,
        "card": "SIM-1",
        "started_at": "2026-12-23T10:00:00Z",
        "ended_at": "2026-12-23T10:05:00Z",
        "stop_reason": "Remote",
        "energy_wh": 900.0,
        "doubt": None,
    }
    readings: list[dict[str, Any]] = [
        {"at": "2026-12-23T10:00:00Z", "energy_wh": 0.0, "power_w": 0.0, "soc": 50.0},
        {"at": "2026-12-23T10:05:00Z", "energy_wh": 900.0, "power_w": 11000.0, "soc": 50.0},
    ]
    assert compare([session], [(row, readings)], is_16=False) == []
    assert compare([session], [], is_16=False) == ["1 sessions, but the server knows 0"]
    for name, wrong in {
        "card": None,
        "ended_at": None,
        "energy_wh": 899.0,
        "doubt": "end_unknown",
    }.items():
        [difference] = compare([session], [(row | {name: wrong}, readings)], is_16=False)
        assert name in difference
    # The server doesn't tell the number that a guest's session had.
    assert compare([session], [(row | {"card": None}, readings)], is_16=False, paid={"1"}) == []
    changed = deepcopy(readings)
    changed[1]["power_w"] = 7000.0
    for other in (readings[:1], changed):
        [difference] = compare([session], [(row, other)], is_16=False)
        assert "readings differ" in difference
    # What a station of 1.6 can't have said at the start, the server can't know either.
    [difference] = compare([session], [(row, readings)], is_16=True)
    assert "4 readings differ" in difference


def test_the_server_shows_a_long_session_with_fewer_readings() -> None:
    ten = datetime(2026, 12, 23, 10, tzinfo=UTC)
    first = Reading(ten, 0, 0, (0.0,), 50.0, "charging", 0, offline=False)
    session = Session(Point(1), "SIM-1", stop_reason="Remote")
    session.readings = [
        replace(first, at=ten + timedelta(seconds=10 * number), energy_wh=number)
        for number in range(600)
    ]
    row = {
        "id": "1",
        "evse": 1,
        "card": "SIM-1",
        "started_at": ten.isoformat(),
        "ended_at": session.readings[-1].at.isoformat(),
        "stop_reason": "Remote",
        "energy_wh": 599,
        "doubt": None,
    }
    readings = [
        {"at": one.at.isoformat(), "energy_wh": one.energy_wh, "power_w": 0, "soc": 50.0}
        for one in session.readings
    ]
    # The first, and then every second one up to the last.
    shown = [readings[0], *readings[1::2]]
    assert compare([session], [(row, shown)], is_16=False) == []
    # It had lost the third one, so of the others it shows other ones.
    left = readings[:2] + readings[3:]
    shown = [
        one
        for number, one in enumerate(left, 1)
        if number == 1 or number * 300 // 599 > (number - 1) * 300 // 599
    ]
    [difference] = compare([session], [(row, shown)], is_16=False)
    assert "readings differ" in difference


@pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
def test_a_fault_ends_the_session(version: type[Talk]) -> None:
    async def scenario() -> None:
        async with running(version.subprotocol) as server:
            now = datetime.now(UTC)
            fault = Span(now + timedelta(seconds=0.3), now + timedelta(seconds=0.8))
            station = Station("CW-1", Settings(points=1), version, faults=lambda _: [fault])
            task = asyncio.create_task(station.run(server.address, "secret"))
            station.plug_in(1, Car(MODELS[1], soc=50))
            station.start(1, "04A1")
            name = "status" if version is Talk16 else "connectorStatus"
            if version is Talk16:
                assert (await server.heard("StopTransaction"))["reason"] == "Other"
            else:
                end = await server.heard("TransactionEvent", lambda m: m["eventType"] == "Ended")
                assert end["transactionInfo"]["stoppedReason"] == "Other"
            broken = await server.heard("StatusNotification", lambda m: m[name] == "Faulted")
            if version is Talk16:
                assert broken["errorCode"] == "GroundFailure"
            assert not await station.hold_card(1, "04A1")
            assert station.remote_start(1, "04A1") == "Rejected"
            station.unplug(1)
            server.messages.clear()
            # Repaired.
            await server.heard("StatusNotification", lambda m: m[name] == "Available")
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    asyncio.run(scenario())


def test_without_a_signal_nothing_arrives_until_it_is_back(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        async with running("ocpp2.0.1") as server:
            now = datetime.now(UTC)
            past = Span(now - timedelta(hours=2), now - timedelta(hours=1))
            silence = Span(now + timedelta(seconds=0.3), now + timedelta(seconds=0.8))
            station = Station("CW-1", Settings(), Talk201, silences=[past, silence])
            task = asyncio.create_task(station.run(server.address, "secret"))
            await server.heard("BootNotification")
            await asyncio.sleep(0.5)
            station.plug_in(1, Car(MODELS[1], soc=50))
            station.start(1, "04A1")
            start = await server.heard("TransactionEvent")
            assert start["offline"]
            assert datetime.now(UTC) > silence.ends
            assert station.troubles["times without a signal"] == 1
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    monkeypatch.setattr(module, "FIRST_WAIT", 0.01)
    asyncio.run(scenario())
