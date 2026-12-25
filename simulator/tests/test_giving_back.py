"""Cars give something back when the server asks for it."""

from typing import Any

import pytest

from chargeweave_simulator.car import EMPTY
from chargeweave_simulator.station import Settings, Station
from chargeweave_simulator.v21 import Talk21
from tests.server import ANSWERS, Server
from tests.test_station import car, play

BOTH_WAYS = Settings(meter_seconds=0.02, both_ways=True)
ALLOWED = {
    "idTokenInfo": {"status": "Accepted"},
    "allowedEnergyTransfer": ["AC_three_phase", "AC_BPT"],
}


def ask_back(server: Server, session: str, watts: float, *, offline: int = 60) -> Any:
    profile = {
        "id": 77,
        "stackLevel": 0,
        "transactionId": session,
        "chargingProfilePurpose": "TxProfile",
        "chargingProfileKind": "Absolute",
        # By the clock that the server tells.
        "validTo": "2027-01-01T10:10:00Z",
        "maxOfflineDuration": offline,
        "chargingSchedule": [
            {
                "id": 1,
                "chargingRateUnit": "W",
                "startSchedule": "2026-12-23T10:00:00Z",
                "chargingSchedulePeriod": [
                    {"startPeriod": 0, "operationMode": "CentralSetpoint", "setpoint": -watts}
                ],
            }
        ],
    }
    return server.tell("SetChargingProfile", evseId=1, chargingProfile=profile)


def test_what_leaves_the_battery_is_more_than_arrives() -> None:
    van = car(50)
    before = van.soc
    given = van.give(3600, 6_900, dc=False)
    assert given == pytest.approx(6_900)
    lost = (before - van.soc) / 100 * van.model.battery_wh
    assert lost == pytest.approx(6_900 / 0.96 / 0.92)
    # It never gives its last.
    van.give(1e6, 6_900, dc=False)
    assert van.soc == pytest.approx(EMPTY)
    assert van.gives(6_900, dc=False) == 0


def test_a_car_gives_back_and_stops() -> None:
    async def scenario(server: Server, station: Station) -> None:
        server.answers["Authorize"] = [ALLOWED]
        server.answers["NotifyEVChargingNeeds"] = [{"status": "NoChargingProfile"}]
        station.plug_in(1, car(60))
        assert await station.hold_card(1, "04A1")
        needs = (await server.heard("NotifyEVChargingNeeds"))["chargingNeeds"]
        assert needs["requestedEnergyTransfer"] == "AC_BPT"
        assert needs["v2xChargingParameters"]["maxDischargePower"] == 11_000

        point = station.points[0]
        assert point.session
        assert (await ask_back(server, point.session.id, 6_900))["status"] == "Accepted"
        assert (point.returned_w, point.power_w, point.status) == (6_900, 0, "charging")
        assert station.amps(point) == (0, 0, 0)

        def gives(heard: dict[str, Any]) -> bool:
            values = heard.get("meterValue", [{"sampledValue": []}])[0]["sampledValue"]
            return any(
                one["measurand"] == "Power.Active.Export" and float(one["value"]) == 6_900
                for one in values
            )

        await server.heard("TransactionEvent", gives)
        cleared = await server.tell("ClearChargingProfile", chargingProfileId=77)
        assert cleared["status"] == "Accepted"
        assert point.returned_w == 0
        assert point.power_w == pytest.approx(11_000)
        again = await server.tell("ClearChargingProfile", chargingProfileId=77)
        assert again["status"] == "Unknown"

    play(Talk21, scenario, BOTH_WAYS)


def test_who_gives_nothing_back() -> None:
    async def scenario(server: Server, station: Station) -> None:
        # The server says nothing, so the car may only charge.
        station.plug_in(1, car(60))
        assert await station.hold_card(1, "04A1")
        await server.heard("TransactionEvent")
        point = station.points[0]
        assert point.session
        assert (await ask_back(server, "another", 6_900))["status"] == "Rejected"
        station.settings.both_ways = False
        assert (await ask_back(server, point.session.id, 6_900))["status"] == "Rejected"
        assert point.returned_w == 0
        assert not [kind for kind, _ in server.messages if kind == "NotifyEVChargingNeeds"]

    assert "NotifyEVChargingNeeds" not in ANSWERS
    play(Talk21, scenario, Settings(meter_seconds=0.02, both_ways=True))


def test_without_a_connection_it_ends() -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.plug_in(1, car(60))
        station.start(1, "04A1")
        point = station.points[0]
        assert point.session
        await ask_back(server, point.session.id, 6_900, offline=0)
        assert point.returned_w == 6_900
        await station.lose_connection(0.1)
        assert point.returned_w == 0
        assert point.power_w == pytest.approx(11_000)

    play(Talk21, scenario, BOTH_WAYS)
