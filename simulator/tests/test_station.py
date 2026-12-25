import asyncio
import contextlib
from collections.abc import Awaitable, Callable

import pytest

from chargeweave_simulator import station as module
from chargeweave_simulator.car import Car, Model
from chargeweave_simulator.station import Settings, Station, Talk
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201
from tests.server import ANSWERS, Server, running


def car(soc: float = 50) -> Car:
    return Car(Model("Plain", 50_000, 11_000, ((0, 50_000), (100, 50_000))), soc=soc)


def play(
    version: type[Talk],
    scenario: Callable[[Server, Station], Awaitable[None]],
    settings: Settings | None = None,
) -> None:
    """Runs the scenario with a connected station."""
    settings = settings or Settings(meter_seconds=0.02)

    async def everything() -> None:
        async with running(version.subprotocol) as server:
            station = Station("CW-1", settings, version)
            task = asyncio.create_task(station.run(server.address, "secret"))
            try:
                await server.heard("BootNotification")
                await scenario(server, station)
            finally:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    asyncio.run(everything())


def test_a_session_in_1_6() -> None:
    async def scenario(server: Server, station: Station) -> None:
        assert server.sign_ins == [("/ocpp/org/CW-1", "CW-1:secret")]
        for evse in (1, 2):
            free = await server.heard("StatusNotification")
            assert (free["connectorId"], free["status"]) == (evse, "Available")
        station.plug_in(2, car())
        assert (await server.heard("StatusNotification"))["status"] == "Preparing"
        station.start(2, "04A1")
        start = await server.heard("StartTransaction")
        assert (start["connectorId"], start["idTag"], start["meterStart"]) == (2, "04A1", 0)
        assert (await server.heard("StatusNotification"))["status"] == "Charging"
        measured = await server.heard("MeterValues")
        assert measured["transactionId"] == 7
        values = {
            sample["measurand"]: float(sample["value"])
            for sample in measured["meterValue"][0]["sampledValue"]
        }
        assert values["Power.Active.Import"] == 11_000
        assert values["Energy.Active.Import.Register"] > 0
        assert values["SoC"] >= 50
        # 80 % is what the car wanted.
        assert (await server.heard("StatusNotification"))["status"] == "SuspendedEV"
        station.unplug(2)
        stop = await server.heard("StopTransaction")
        assert (stop["transactionId"], stop["reason"]) == (7, "EVDisconnected")
        # 30 % of the battery, and what is lost on the way.
        assert stop["meterStop"] == round(15_000 / 0.92 / 0.96)
        await server.heard("StatusNotification", lambda status: status["status"] == "Available")

    play(Talk16, scenario, Settings(meter_seconds=0.02, speed=100_000))


def test_a_session_in_2_0_1() -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        events = [await server.heard("TransactionEvent") for _ in range(2)]
        station.stop(1, "Remote")
        events.append(await server.heard("TransactionEvent", lambda e: e["eventType"] == "Ended"))
        started, updated, ended = events
        assert started["eventType"] == "Started"
        assert started["idToken"] == {"idToken": "04A1", "type": "ISO14443"}
        assert started["evse"] == {"id": 1, "connectorId": 1}
        assert updated["transactionInfo"]["chargingState"] == "Charging"
        assert ended["transactionInfo"]["stoppedReason"] == "Remote"
        assert ended["triggerReason"] == "RemoteStop"
        assert len({event["transactionInfo"]["transactionId"] for event in events}) == 1
        assert [started["seqNo"], updated["seqNo"]] == [0, 1]
        assert ended["seqNo"] > 1

    play(Talk201, scenario)


@pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
def test_a_refused_card_doesnt_charge(version: type[Talk]) -> None:
    info = "idTagInfo" if version is Talk16 else "idTokenInfo"

    async def scenario(server: Server, station: Station) -> None:
        server.answers["Authorize"] = [
            {info: {"status": "Blocked"}},
            {info: {"status": "Accepted"}},
        ]
        station.plug_in(1, car())
        assert not await station.hold_card(1, "04A1")
        assert station.points[0].session is None
        assert await station.hold_card(1, "04B2")
        assert station.points[0].session

    play(version, scenario)


@pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
def test_a_session_the_server_refuses_ends(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        invalid = {"status": "Invalid"}
        server.answers["StartTransaction"] = [{"transactionId": 8, "idTagInfo": invalid}]
        server.answers["TransactionEvent"].insert(0, {"idTokenInfo": invalid})
        station.plug_in(1, car())
        station.start(1, "04A1")
        if version is Talk16:
            stop = await server.heard("StopTransaction")
            assert (stop["transactionId"], stop["reason"]) == (8, "DeAuthorized")
        else:
            end = await server.heard("TransactionEvent", lambda m: m["eventType"] == "Ended")
            assert end["transactionInfo"]["stoppedReason"] == "DeAuthorized"
            assert end["triggerReason"] == "Deauthorized"
        assert station.points[0].session is None

    play(version, scenario)


def test_nothing_is_lost_when_the_connection_breaks(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        await server.heard("StartTransaction")
        server.answers["StopTransaction"].insert(0, None)
        station.unplug(1)
        await server.heard("BootNotification")
        assert (await server.heard("StopTransaction"))["transactionId"] == 7
        assert len(server.sign_ins) == 2

    monkeypatch.setattr(module, "FIRST_WAIT", 0.01)
    play(Talk16, scenario)


def test_a_station_connects_again_when_the_server_answers_with_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario(server: Server, station: Station) -> None:
        await server.heard("BootNotification")
        assert len(server.sign_ins) == 2

    async def everything() -> None:
        async with running("ocpp1.6") as server:
            server.answers["BootNotification"].insert(0, "InternalError")
            station = Station("CW-1", Settings(), Talk16)
            task = asyncio.create_task(station.run(server.address, "secret"))
            await server.heard("BootNotification")
            await scenario(server, station)
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    monkeypatch.setattr(module, "FIRST_WAIT", 0.01)
    asyncio.run(everything())


def test_what_the_server_asks_for_in_1_6() -> None:
    async def scenario(server: Server, station: Station) -> None:
        start = {"connectorId": 1, "idTag": "WEB"}
        assert await server.tell("RemoteStartTransaction", **start) == {"status": "Accepted"}
        # A car came for it.
        assert (await server.heard("StartTransaction"))["idTag"] == "WEB"
        assert await server.tell("RemoteStartTransaction", **start) == {"status": "Rejected"}
        await server.heard("MeterValues")
        off = {"connectorId": 0, "type": "Inoperative"}
        assert await server.tell("ChangeAvailability", **off) == {"status": "Scheduled"}
        assert await server.tell("RemoteStopTransaction", transactionId=8) == {"status": "Rejected"}
        assert await server.tell("RemoteStopTransaction", transactionId=7) == {"status": "Accepted"}
        assert (await server.heard("StopTransaction"))["reason"] == "Remote"
        closed = [
            await server.heard("StatusNotification", lambda s: s["status"] == "Unavailable")
            for _ in range(2)
        ]
        assert {status["connectorId"] for status in closed} == {1, 2}
        assert await server.tell("UnlockConnector", connectorId=1) == {"status": "Unlocked"}
        assert await server.tell("UnlockConnector", connectorId=3) == {"status": "NotSupported"}

    play(Talk16, scenario)


def test_what_the_server_asks_for_in_2_0_1() -> None:
    async def scenario(server: Server, station: Station) -> None:
        start = {"idToken": {"idToken": "WEB", "type": "Central"}, "remoteStartId": 5}
        assert await server.tell("RequestStartTransaction", **start) == {"status": "Accepted"}
        started = await server.heard("TransactionEvent")
        assert started["triggerReason"] == "RemoteStart"
        assert started["transactionInfo"]["remoteStartId"] == 5
        session = {"transactionId": started["transactionInfo"]["transactionId"]}
        assert await server.tell("RequestStopTransaction", **session) == {"status": "Accepted"}
        await server.heard("TransactionEvent", lambda event: event["eventType"] == "Ended")
        off = {"operationalStatus": "Inoperative", "evse": {"id": 2}}
        assert await server.tell("ChangeAvailability", **off) == {"status": "Accepted"}
        assert (
            await server.heard(
                "StatusNotification",
                lambda s: s["evseId"] == 2 and s["connectorStatus"] != "Available",
            )
        )["connectorStatus"] == "Unavailable"

    play(Talk201, scenario)


@pytest.mark.parametrize(
    ("version", "at_once", "message"),
    [(Talk16, "Hard", "StopTransaction"), (Talk201, "Immediate", "TransactionEvent")],
)
def test_a_restart_ends_the_sessions_and_comes_back(
    version: type[Talk], at_once: str, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        assert await server.tell("Reset", type=at_once) == {"status": "Accepted"}
        await server.heard(message, lambda m: m.get("eventType", "Ended") == "Ended")
        await server.heard("BootNotification")

    monkeypatch.setattr(module, "FIRST_WAIT", 0.01)
    play(version, scenario)


def test_a_station_that_isnt_wanted_yet_asks_again() -> None:
    async def scenario(server: Server, station: Station) -> None:
        # The first answer was "Pending", with one second to wait.
        await server.heard("BootNotification")
        await server.heard("Heartbeat")

    async def everything() -> None:
        async with running("ocpp1.6") as server:
            accepted = ANSWERS["BootNotification"]
            pending = accepted | {"status": "Pending", "interval": 1}
            server.answers["BootNotification"] = [pending, accepted]
            station = Station("CW-1", Settings(heartbeat_seconds=0.05), Talk16)
            task = asyncio.create_task(station.run(server.address, "secret"))
            await server.heard("BootNotification")
            await scenario(server, station)
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    asyncio.run(everything())


def test_a_fast_charger_gives_more_than_the_cars_own_charger_takes() -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        measured = await server.heard("MeterValues")
        samples = measured["meterValue"][0]["sampledValue"]
        [power] = [s["value"] for s in samples if s["measurand"] == "Power.Active.Import"]
        assert float(power) == 50_000
        await server.heard("StatusNotification", lambda status: status["status"] == "SuspendedEV")
        station.unplug(1)
        # Nothing is lost in the car's own charger.
        assert (await server.heard("StopTransaction"))["meterStop"] == round(15_000 / 0.96)

    play(Talk16, scenario, Settings(meter_seconds=0.02, speed=10_000, power_w=150_000))


@pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
def test_no_car_comes_once_the_station_comes_to_rest(version: type[Talk]) -> None:
    async def scenario(_: Server, station: Station) -> None:
        station.plug_in(1, car())
        station.start(1, "04A1")
        await station.come_to_rest()
        # Paid just before the end, for instance.
        assert station.remote_start(1, "04A1") == "Rejected"
        assert not any(point.car or point.session for point in station.points)

    play(version, scenario)
