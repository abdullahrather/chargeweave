"""Stations keep the cards themselves, for when they have no connection."""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import text
from websockets import InvalidStatus

from chargeweave.gateway.server import Arrivals

from .test_gateway import Charger, Setup, setup

__all__ = ["setup"]

type Answers = Callable[[str, dict[str, Any]], dict[str, Any]]


class Keeper:
    """A station that keeps cards, and answers what the gateway asks on its way."""

    def __init__(self, version: str, *, at_once: str = "2", enabled: str = "false") -> None:
        self.version = version
        self.settings = {"enabled": enabled, "offline": "true", "at_once": at_once}
        self.keeps_cards = True
        self.answer = "Accepted"
        self.switched: list[str] = []
        self.numbers: list[int] = []
        self.cards: dict[str, str] = {}

    async def listen(self, charger: Charger, until: Callable[[], bool]) -> None:
        while not until():
            _, unique_id, action, payload = json.loads(
                await asyncio.wait_for(charger.socket.recv(), 5)
            )
            answer = getattr(self, action)(payload)
            await charger.socket.send(json.dumps([3, unique_id, answer]))

    def GetConfiguration(self, payload: dict[str, Any]) -> dict[str, Any]:
        names = ("LocalAuthListEnabled", "LocalAuthorizeOffline", "SendLocalListMaxLength")
        assert payload["key"] == list(names)
        if not self.keeps_cards:
            return {"unknownKey": list(names)}
        return {
            "configurationKey": [
                {"key": name, "readonly": False, "value": value}
                for name, value in zip(names, self.settings.values(), strict=True)
            ]
        }

    def ChangeConfiguration(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert payload["value"] == "true"
        self.switched.append(payload["key"])
        return {"status": "Accepted"}

    def GetVariables(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "getVariableResult": [
                asked
                | (
                    {"attributeStatus": "Accepted", "attributeValue": value}
                    if self.keeps_cards
                    else {"attributeStatus": "UnknownComponent"}
                )
                for asked, value in zip(
                    payload["getVariableData"], self.settings.values(), strict=True
                )
            ]
        }

    def SetVariables(self, payload: dict[str, Any]) -> dict[str, Any]:
        [asked] = payload["setVariableData"]
        self.switched.append(asked["component"]["name"] + asked["variable"]["name"])
        assert asked.pop("attributeValue") == "true"
        return {"setVariableResult": [asked | {"attributeStatus": "Accepted"}]}

    def SendLocalList(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.answer == "Accepted":
            number = int(payload.get("listVersion") or payload["versionNumber"])
            assert not self.numbers or number > self.numbers[-1]
            self.numbers.append(number)
            if payload["updateType"] == "Full":
                self.cards = {}
            for card in payload.get("localAuthorizationList", []):
                if self.version == "ocpp1.6":
                    self.cards[card["idTag"]] = card["idTagInfo"]["status"]
                else:
                    self.cards[card["idToken"]["idToken"]] = card["idTokenInfo"]["status"]
        return {"status": self.answer}


async def change(setup: Setup, method: str, path: str, **body: Any) -> dict[str, Any]:
    url = f"{setup.base}/cards{path}"
    status, answer = await asyncio.to_thread(setup.api.call, method, url, body or None, setup.token)
    assert status < 300, answer
    return dict(answer or {})


async def kept(setup: Setup, *, want: bool) -> None:
    """Waits until the API says so."""
    async with asyncio.timeout(5):
        while (await setup.shown())["keeps_cards"] is not want:  # noqa: ASYNC110
            await asyncio.sleep(0.02)


@pytest.fixture
def without_cards(setup: Setup) -> Setup:
    with setup.owner.begin() as db:
        db.execute(text("UPDATE stations SET cards_version = 0"))
    return setup


@pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
def test_a_station_gets_the_cards_and_their_changes(without_cards: Setup, version: str) -> None:
    setup = without_cards

    async def scenario() -> None:
        long = "THIS-IS-LONGER-THAN-20"
        for number in ("B", "C", long):
            await change(setup, "POST", "", number=number, label=number, blocked=number == "B")
        station = Keeper(version)
        want = {"04A1": "Accepted", "B": "Blocked", "C": "Accepted"}
        if version != "ocpp1.6":
            want[long] = "Accepted"
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            assert not (await setup.shown())["keeps_cards"]
            await station.listen(charger, lambda: station.cards == want)
            assert station.numbers == [1, 2], "two parts, because two is what fits"
            assert station.switched == [
                "LocalAuthListEnabled" if version == "ocpp1.6" else "LocalAuthListCtrlrEnabled"
            ]
            await kept(setup, want=True)

            card = await change(setup, "POST", "", number="D", label="D")
            await station.listen(charger, lambda: "D" in station.cards)
            await change(setup, "DELETE", f"/{card['id']}")
            await station.listen(
                charger, lambda: "D" not in station.cards and len(station.cards) == len(want)
            )
            await kept(setup, want=True)
        # It still has them, so there is nothing to send.
        async with setup.connect(version) as socket:
            await Charger(socket).call("Heartbeat", {})
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(socket.recv(), 0.3)

    setup.run(scenario)


@pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
def test_a_station_that_keeps_no_cards_is_left_alone(without_cards: Setup, version: str) -> None:
    async def scenario() -> None:
        station = Keeper(version)
        station.keeps_cards = False
        async with without_cards.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.5):
                    await station.listen(charger, lambda: False)
            assert station.numbers == []
        assert not (await without_cards.shown())["keeps_cards"]

    without_cards.run(scenario)


def test_a_refused_list_is_sent_again_with_the_next_connection(without_cards: Setup) -> None:
    async def scenario() -> None:
        station = Keeper("ocpp1.6", at_once="nonsense", enabled="true")
        station.answer = "Failed"
        async with without_cards.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.5):
                    await station.listen(charger, lambda: False)
        assert not (await without_cards.shown())["keeps_cards"]
        station.answer = "Accepted"
        async with without_cards.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            await station.listen(charger, lambda: bool(station.cards))
            assert (station.numbers, station.switched) == ([2], [])
            await kept(without_cards, want=True)

    without_cards.run(scenario)


def test_stations_that_want_to_connect_go_first(
    without_cards: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = without_cards
    monkeypatch.setattr(Arrivals, "MOST", 1)
    monkeypatch.setattr(Arrivals, "BACK_WITHIN", 1)

    async def scenario() -> None:
        async with setup.connect() as socket:
            with pytest.raises(InvalidStatus):
                await setup.connect()
            refused = time.monotonic()
            charger, station = Charger(socket), Keeper("ocpp1.6")
            await charger.call("Heartbeat", {})
            await station.listen(charger, lambda: station.cards != {})
            assert time.monotonic() - refused > 0.9

    setup.run(scenario)


def test_a_deleted_station_gets_no_cards(setup: Setup, caplog: pytest.LogCaptureFixture) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call("Heartbeat", {})
            url = f"{setup.base}/stations/{setup.station['id']}"
            await asyncio.to_thread(setup.api.call, "DELETE", url, None, setup.token)
            await change(setup, "POST", "", number="D", label="D")
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(socket.recv(), 0.5)
        assert "failed" not in caplog.text

    setup.run(scenario)
