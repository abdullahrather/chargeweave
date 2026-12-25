import json
from typing import Any

import pytest

from chargeweave_simulator.rollout import compare, compare_settings
from chargeweave_simulator.station import BadUpdate, Settings, Station, Talk
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201
from tests.server import Server
from tests.test_station import play

ADDRESS = "https://files.example.com/simulator-1.1.bin"


async def update(server: Server) -> Any:
    if server.protocol == "ocpp1.6":
        return await server.tell(
            "UpdateFirmware", location=ADDRESS, retrieveDate="2027-01-01T10:00:00Z"
        )
    firmware = {"location": ADDRESS, "retrieveDateTime": "2027-01-01T10:00:00Z"}
    return await server.tell("UpdateFirmware", requestId=7, firmware=firmware)


BEAT = {"component": {"name": "OCPPCommCtrlr"}, "variable": {"name": "HeartbeatInterval"}}


async def set_heartbeat(server: Server) -> Any:
    if server.protocol == "ocpp1.6":
        return await server.tell("ChangeConfiguration", key="HeartbeatInterval", value="120")
    return await server.tell("SetVariables", setVariableData=[BEAT | {"attributeValue": "120"}])


async def heartbeat(server: Server) -> Any:
    if server.protocol == "ocpp1.6":
        return await server.tell("GetConfiguration", key=["HeartbeatInterval"])
    return await server.tell("GetVariables", getVariableData=[BEAT])


async def booted(server: Server) -> str:
    said = await server.heard("BootNotification")
    return str(said.get("chargingStation", said)["firmwareVersion"])


@pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
@pytest.mark.parametrize(
    ("bad", "last", "then"),
    [
        (None, "Installed", "1.1"),
        ("old", "Installed", "1.0"),
        ("download", "DownloadFailed", None),
        ("install", "InstallationFailed", None),
    ],
)
def test_new_firmware(
    version: type[Talk], bad: BadUpdate | None, last: str, then: str | None
) -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.settings.bad_update = bad
        station.settings.update_seconds = 0.01
        assert "Accepted" in json.dumps(await set_heartbeat(server))
        assert '"120"' in json.dumps(await heartbeat(server))
        assert await update(server) == ({} if version is Talk16 else {"status": "Accepted"})
        said = await server.heard("FirmwareStatusNotification", lambda one: one["status"] == last)
        assert said.get("requestId") == (None if version is Talk16 else 7)
        if then:
            assert await booted(server) == then
        assert station.firmware == (then or "1.0")
        assert station.configuration["HeartbeatInterval"] == ("300" if then == "1.1" else "120")

    play(version, scenario)


def test_a_newer_station_can_refuse_it() -> None:
    async def scenario(server: Server, station: Station) -> None:
        station.settings.bad_update = "refused"
        assert await update(server) == {"status": "Rejected"}

    play(Talk201, scenario)


def test_what_the_server_says_is_compared() -> None:
    good, bad = (Station(name, Settings(), Talk16) for name in ("A", "B"))
    good.firmware = "2.0"
    bad.settings.bad_update = "install"
    added = [{"id": "1"}, {"id": "2"}]
    fine = {"station_id": "1", "status": "done", "failure": None, "firmware_version": "2.0"}
    failed = {
        "station_id": "2",
        "status": "failed",
        "failure": "install",
        "firmware_version": "1.0",
    }
    assert compare([good, bad], added, [fine, failed]) == []
    assert len(compare([good, bad], added, [fine, failed | {"failure": "download"}])) == 1
    assert len(compare([good, bad], added, [failed])) == 1


def test_what_the_server_says_of_settings_is_compared() -> None:
    stations = [Station("A", Settings(), Talk16), Station("B", Settings(), Talk201)]
    stations[1].configuration["HeartbeatInterval"] = "120"
    old: dict[str, str | None] = {"HeartbeatInterval": "300", "MeterValueSampleInterval": "60"}
    new: dict[str, str | None] = {
        "OCPPCommCtrlr.HeartbeatInterval": "120",
        "SampledDataCtrlr.TxUpdatedInterval": "60",
    }
    assert compare_settings(stations, [old, new]) == []
    assert len(compare_settings(stations, [old | {"HeartbeatInterval": "120"}, {}])) == 2
