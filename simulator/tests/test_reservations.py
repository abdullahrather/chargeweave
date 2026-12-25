from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from chargeweave_simulator.station import Station, Talk
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201
from tests.server import ANSWERS, Server
from tests.test_station import car, play

VERSIONS = pytest.mark.parametrize("version", [Talk16, Talk201, Talk21])
CARD = "04A1"


async def reserve(
    server: Server, number: int = 5, evse: int = 1, card: str = CARD, seconds: float = 3600
) -> str:
    until = (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat()
    if server.protocol == "ocpp1.6":
        what: dict[str, Any] = {
            "connectorId": evse,
            "expiryDate": until,
            "idTag": card,
            "reservationId": number,
        }
    else:
        token = {"idToken": card, "type": "ISO14443"}
        what = {"id": number, "expiryDateTime": until, "idToken": token, "evseId": evse}
    return str((await server.tell("ReserveNow", **what))["status"])


async def status(server: Server, wanted: str) -> None:
    name = "status" if server.protocol == "ocpp1.6" else "connectorStatus"
    await server.heard("StatusNotification", lambda payload: payload[name] == wanted)


@pytest.fixture(autouse=True)
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    boot = {
        "currentTime": datetime.now(UTC).isoformat(),
        "interval": 300,
        "status": "Accepted",
    }
    monkeypatch.setitem(ANSWERS, "BootNotification", boot)


@VERSIONS
def test_a_charging_point_is_kept_for_a_card(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        assert await reserve(server) == "Accepted"
        await status(server, "Reserved")
        station.plug_in(1, car())
        assert not await station.hold_card(1, "OTHER")
        assert await station.hold_card(1, CARD.lower())
        if version is Talk16:
            assert (await server.heard("StartTransaction"))["reservationId"] == 5
        else:
            assert (await server.heard("TransactionEvent"))["reservationId"] == 5
        station.unplug(1)
        station.plug_in(1, car())
        assert await station.hold_card(1, "OTHER"), "it was only for one session"

    play(version, scenario)


@VERSIONS
def test_what_can_not_be_kept(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        assert await reserve(server, evse=3) == "Rejected"
        station.plug_in(1, car())
        assert await reserve(server) == "Occupied"
        station.set_available(2, False)
        assert await reserve(server, evse=2) == "Unavailable"
        station.set_available(2, True)
        assert await reserve(server, evse=2) == "Accepted"
        assert await reserve(server, number=6, evse=2) == "Occupied"
        assert await reserve(server, evse=2) == "Accepted", "the same one may change"

    play(version, scenario)


@VERSIONS
def test_it_ends_when_it_is_cancelled_or_its_time_is_over(version: type[Talk]) -> None:
    async def scenario(server: Server, station: Station) -> None:
        for _ in station.points:
            await status(server, "Available")
        assert await reserve(server) == "Accepted"
        cancel = {"reservationId": 5}
        assert await server.tell("CancelReservation", **cancel) == {"status": "Accepted"}
        await status(server, "Available")
        assert await server.tell("CancelReservation", **cancel) == {"status": "Rejected"}

        assert await reserve(server, number=6, seconds=0.2) == "Accepted"
        await status(server, "Available")
        if version is not Talk16:
            told = await server.heard("ReservationStatusUpdate")
            assert told == {"reservationId": 6, "reservationUpdateStatus": "Expired"}

    play(version, scenario)
