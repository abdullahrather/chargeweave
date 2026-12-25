"""The gateway, with stations that speak OCPP to it over real connections."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import PostgresDsn
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine
from websockets import ConnectionClosed, InvalidStatus, Subprotocol
from websockets.asyncio.client import ClientConnection, connect
from websockets.headers import build_authorization_basic

from chargeweave import database, gateways
from chargeweave.background import clean_up
from chargeweave.config import Settings
from chargeweave.database import Sessions
from chargeweave.gateway import server
from chargeweave.gateway.server import Arrivals, gateway, port_of

from .conftest import Api

BOOT_16 = {
    "chargePointVendor": "Voltwerk",
    "chargePointModel": "Duo 22",
    "chargePointSerialNumber": "VW-0042",
    "firmwareVersion": "1.4.0",
}
BOOT_201 = {
    "reason": "PowerUp",
    "chargingStation": {
        "vendorName": "Voltwerk",
        "model": "Duo 22",
        "serialNumber": "VW-0042",
        "firmwareVersion": "1.4.0",
    },
}

# Stands for the number a command gets.
CARD = "THE-COMMAND"


class Charger:
    """The station's end of a connection."""

    def __init__(self, socket: ClientConnection) -> None:
        self.socket = socket

    async def say(self, message: Any) -> Any:
        """Sends a message and returns the answer to it."""
        await self.socket.send(message if isinstance(message, str) else json.dumps(message))
        return json.loads(await asyncio.wait_for(self.socket.recv(), 5))

    async def call(self, action: str, payload: dict[str, Any]) -> Any:
        kind, unique_id, answer = await self.say([2, "m-1", action, payload])
        assert (kind, unique_id) == (3, "m-1"), answer
        return answer


@dataclass
class Setup:
    """An organisation with one station, and what is needed to connect to it."""

    api: Api
    owner: Engine
    token: str
    base: str
    station: dict[str, Any]
    settings: Settings
    port: int = 0

    def run(self, scenario: Callable[[], Awaitable[None]]) -> None:
        async def main() -> None:
            async with gateway(self.settings, "127.0.0.1", 0) as server, asyncio.timeout(20):
                self.port = port_of(server)
                await scenario()

        asyncio.run(main())

    def connect(self, version: str = "ocpp1.6", **changes: str) -> connect:
        organisation = changes.get("organisation", self.base.split("/")[-1])
        identity = changes.get("identity", "CW-1")
        user = changes.get("user", identity)
        password = changes.get("password", self.station["password"])
        return connect(
            f"ws://127.0.0.1:{self.port}/ocpp/{organisation}/{identity}",
            subprotocols=[Subprotocol(name) for name in version.split()],
            additional_headers={"Authorization": build_authorization_basic(user, password)},
        )

    async def shown(self) -> dict[str, Any]:
        """The station as the API shows it."""
        path = f"{self.base}/stations/{self.station['id']}"
        status, answer = await asyncio.to_thread(self.api.call, "GET", path, None, self.token)
        assert status == 200
        return dict(answer)

    def messages(self) -> list[tuple[bool, str]]:
        with self.owner.connect() as db:
            rows = db.execute(
                text("SELECT from_station, content FROM station_messages ORDER BY id")
            )
            return [(row.from_station, row.content) for row in rows]


@pytest.fixture
def setup(api: Api, owner: Engine, database_url: str) -> Setup:
    token = api.account("mira@example.com")
    base = f"/organisations/{api.organisation(token)}"
    site = api.post(f"{base}/sites", 201, token, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, token, name="One", identity="CW-1")
    api.post(f"{base}/cards", 201, token, number="04A1", label="Van 1")
    # As if the station had it already. How it gets there is in test_card_lists.py.
    with owner.begin() as db:
        db.execute(text("UPDATE stations SET cards_version = 1"))
    settings = Settings(database_url=PostgresDsn(database_url))
    return Setup(api, owner, token, base, station, settings)


@pytest.mark.parametrize(
    ("offered", "version", "boot"),
    [
        ("ocpp1.6", "1.6", BOOT_16),
        ("ocpp2.0.1", "2.0.1", BOOT_201),
        ("ocpp1.6 ocpp2.0.1", "2.0.1", BOOT_201),
        ("ocpp2.1", "2.1", BOOT_201),
        ("ocpp1.6 ocpp2.0.1 ocpp2.1", "2.1", BOOT_201),
    ],
)
def test_a_station_connects_and_says_what_it_is(
    setup: Setup, offered: str, version: str, boot: dict[str, Any]
) -> None:
    async def scenario() -> None:
        before = await setup.shown()
        assert (before["online"], before["last_seen_at"], before["vendor"]) == (False, None, None)
        async with setup.connect(offered) as socket:
            answer = await Charger(socket).call("BootNotification", boot)
            assert (answer["status"], answer["interval"]) == ("Accepted", 300)
            shown = await setup.shown()
            assert shown["online"]
            assert {
                key: shown[key]
                for key in ("ocpp_version", "vendor", "model", "serial_number", "firmware_version")
            } == {
                "ocpp_version": version,
                "vendor": "Voltwerk",
                "model": "Duo 22",
                "serial_number": "VW-0042",
                "firmware_version": "1.4.0",
            }
        while (await setup.shown())["online"]:  # noqa: ASYNC110  # nothing tells us when
            await asyncio.sleep(0.05)
        assert (await setup.shown())["last_seen_at"]

    setup.run(scenario)


def test_only_so_many_connect_at_once(setup: Setup, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Arrivals, "MOST", 1)

    async def scenario() -> None:
        # Being refused for another reason leaves the place free.
        with pytest.raises(InvalidStatus):
            await setup.connect(password="wrong")
        async with setup.connect() as socket:
            with pytest.raises(InvalidStatus) as refused:
                await setup.connect()
            assert refused.value.response.status_code == 503
            assert refused.value.response.headers["Retry-After"] == "10"
            # The first one is done once it has an answer.
            await Charger(socket).call("BootNotification", BOOT_16)
            async with setup.connect():
                pass

    setup.run(scenario)


def test_a_missing_database_does_not_use_up_the_places(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Arrivals, "MOST", 1)

    async def unreachable(*_: Any) -> None:
        raise TimeoutError

    async def scenario() -> None:
        with monkeypatch.context() as away:
            away.setattr(server, "sign_in", unreachable)
            with pytest.raises(InvalidStatus) as refused:
                await setup.connect()
        assert refused.value.response.status_code == 503
        async with setup.connect():
            pass

    setup.run(scenario)


@pytest.mark.parametrize(
    ("version", "changes", "status"),
    [
        # Nothing that PostgreSQL could look for.
        ("ocpp1.6", {"identity": "%00", "user": "\0"}, 401),
        ("ocpp1.5", {}, 400),
    ],
    ids=["a name that can't be", "an unknown version"],
)
def test_whoever_cannot_get_in_leaves_the_place_free(
    setup: Setup,
    monkeypatch: pytest.MonkeyPatch,
    version: str,
    changes: dict[str, str],
    status: int,
) -> None:
    monkeypatch.setattr(Arrivals, "MOST", 1)

    async def scenario() -> None:
        with pytest.raises(InvalidStatus) as refused:
            await setup.connect(version, **changes)
        async with setup.connect():
            pass
        assert refused.value.response.status_code == status

    setup.run(scenario)


def test_whoever_says_nothing_does_not_keep_others_out(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Arrivals, "MOST", 1)
    monkeypatch.setattr(Arrivals, "SECONDS", 0.05)

    async def scenario() -> None:
        async with setup.connect():
            await asyncio.sleep(0.1)
            async with setup.connect():
                pass

    setup.run(scenario)


def test_the_status_of_connectors_in_1_6(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            for connector, status, error in (
                (0, "Unavailable", "NoError"),
                (2, "Available", "NoError"),
                (1, "SuspendedEV", "NoError"),
                (2, "Faulted", "GroundFailure"),
            ):
                await charger.call(
                    "StatusNotification",
                    {"connectorId": connector, "status": status, "errorCode": error},
                )
            shown = await setup.shown()
            assert (shown["status"], shown["error"]) == ("unavailable", None)
            assert [
                (c["evse"], c["connector"], c["status"], c["error"]) for c in shown["connectors"]
            ] == [(1, 1, "suspended_by_car", None), (2, 1, "faulted", "GroundFailure")]

    setup.run(scenario)


def test_the_status_of_connectors_in_2_0_1(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect("ocpp2.0.1") as socket:
            for connector, status in ((1, "Occupied"), (2, "Unavailable")):
                await Charger(socket).call(
                    "StatusNotification",
                    {
                        "timestamp": "2026-12-23T10:00:00Z",
                        "evseId": 1,
                        "connectorId": connector,
                        "connectorStatus": status,
                    },
                )
            shown = await setup.shown()
            assert shown["status"] is None
            assert [(c["evse"], c["connector"], c["status"]) for c in shown["connectors"]] == [
                (1, 1, "occupied"),
                (1, 2, "unavailable"),
            ]

    setup.run(scenario)


@pytest.mark.parametrize(
    "wrong",
    [
        {"password": "wrong"},
        {"identity": "CW-2"},
        {"user": "CW-2"},
        {"organisation": "0198f4a0-0000-7000-8000-000000000000"},
    ],
)
def test_only_a_known_station_with_its_password_gets_in(
    setup: Setup, wrong: dict[str, str]
) -> None:
    async def scenario() -> None:
        with pytest.raises(InvalidStatus) as refused:
            async with setup.connect(**wrong):
                pass
        assert refused.value.response.status_code == 401
        assert refused.value.response.headers["WWW-Authenticate"].startswith("Basic")

    setup.run(scenario)


def test_other_doors_are_closed(setup: Setup) -> None:
    async def scenario() -> None:
        for path, version, want in (
            ("", "ocpp1.6", 404),
            ("ocpp/not-an-id/CW-1", "ocpp1.6", 404),
            (f"ocpp{setup.base.removeprefix('/organisations')}/CW-1", "ocpp1.6", 401),
        ):
            with pytest.raises(InvalidStatus) as refused:
                await connect(
                    f"ws://127.0.0.1:{setup.port}/{path}", subprotocols=[Subprotocol(version)]
                )
            assert refused.value.response.status_code == want, path
        with pytest.raises(InvalidStatus) as refused:
            async with setup.connect("ocpp1.5"):
                pass
        assert refused.value.response.status_code == 400

    setup.run(scenario)


def test_every_message_but_heartbeats_is_kept_as_it_was_sent(setup: Setup) -> None:
    boot = json.dumps([2, "a", "BootNotification", BOOT_16])
    # Not what the version allows, not JSON, and a message nobody knows.
    invalid = '[2, "b", "StatusNotification", {"connectorId": "one"}]'
    unknown = '[2,"c","MakeCoffee",{}]'

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await socket.send("not \x00 JSON")
            answers = [await charger.say(message) for message in (boot, invalid, unknown)]
            assert [answer[0] for answer in answers] == [3, 4, 4]
            beat = await charger.say([2, "d", "Heartbeat", {}])
            assert beat[2]["currentTime"].endswith("Z")
        kept = setup.messages()
        assert [content for from_station, content in kept if from_station] == [
            "not \ufffd JSON",
            boot,
            invalid,
            unknown,
        ]
        assert [json.loads(content)[:2] for from_station, content in kept if not from_station] == [
            [3, "a"],
            [4, "b"],
            [4, "c"],
        ]

    setup.run(scenario)


@pytest.mark.parametrize("text", ["a\x00b", "a\ud800b"])
def test_a_text_that_cant_be_saved_harms_only_its_own_message(setup: Setup, text: str) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            wrong = [2, "a", "BootNotification", {**BOOT_16, "chargePointVendor": text}]
            assert (await charger.say(wrong))[0] == 4
            await charger.call("BootNotification", BOOT_16)
            assert (await setup.shown())["vendor"] == "Voltwerk"
        # As JSON writes it, it can be kept.
        assert json.dumps(wrong) in [content for _, content in setup.messages()]

    setup.run(scenario)


def test_a_new_connection_takes_over_from_the_last_one(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as old:
            await Charger(old).call("BootNotification", BOOT_16)
            async with setup.connect() as new:
                await Charger(new).call("BootNotification", BOOT_16)
                await old.send('[2,"z","Heartbeat",{}]')
                with pytest.raises(ConnectionClosed) as closed:
                    await old.recv()
                assert closed.value.rcvd and closed.value.rcvd.code == 1008
                # The old one's goodbye doesn't take the station offline.
                await Charger(new).call("Heartbeat", {})
                assert (await setup.shown())["online"]

    setup.run(scenario)


@pytest.mark.parametrize(("method", "path"), [("POST", "/password"), ("DELETE", "")])
def test_a_new_password_or_deleting_the_station_ends_the_connection(
    setup: Setup, method: str, path: str
) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call("BootNotification", BOOT_16)
            url = f"{setup.base}/stations/{setup.station['id']}{path}"
            await asyncio.to_thread(setup.api.call, method, url, None, setup.token)
            await socket.send(json.dumps([2, "z", "BootNotification", BOOT_16]))
            with pytest.raises(ConnectionClosed):
                await socket.recv()
        with pytest.raises(InvalidStatus):
            async with setup.connect():
                pass

    setup.run(scenario)


def test_a_silent_station_counts_as_offline(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call("Heartbeat", {})
            with setup.owner.begin() as db:
                db.execute(text("UPDATE stations SET last_seen_at = now() - interval '12 minutes'"))
            assert not (await setup.shown())["online"]
            await Charger(socket).call("Heartbeat", {})
            assert (await setup.shown())["online"]

    setup.run(scenario)


def test_old_messages_are_deleted(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call("BootNotification", BOOT_16)

    setup.run(scenario)
    with setup.owner.begin() as db:
        db.execute(
            text(
                "UPDATE station_messages SET created_at = now() - interval '31 days'"
                " WHERE from_station"
            )
        )
    setup.api.in_server(clean_up)
    assert [from_station for from_station, _ in setup.messages()] == [False]


async def sessions(setup: Setup, only: str = "") -> list[dict[str, Any]]:
    path = f"{setup.base}/charging-sessions?station_id={setup.station['id']}{only}"
    status, answer = await asyncio.to_thread(setup.api.call, "GET", path, None, setup.token)
    assert status == 200
    return [dict(session) for session in answer]


def test_a_charging_session_in_1_6(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            card = await charger.call("Authorize", {"idTag": "04A1"})
            assert card["idTagInfo"]["status"] == "Accepted"
            start = {
                "connectorId": 2,
                "idTag": "04A1",
                "meterStart": 5000,
                "timestamp": "2026-12-23T10:00:00Z",
            }
            number = (await charger.call("StartTransaction", start))["transactionId"]
            # Its answer got lost: the station says it again, and it is still one session.
            assert (await charger.call("StartTransaction", start))["transactionId"] == number
            await charger.call(
                "MeterValues",
                {
                    "connectorId": 2,
                    "transactionId": number,
                    "meterValue": [
                        {
                            "timestamp": "2026-12-23T10:10:00Z",
                            "sampledValue": [
                                {"value": "6.5", "unit": "kWh"},
                                {
                                    "value": "9000",
                                    "unit": "W",
                                    "measurand": "Power.Active.Import",
                                },
                            ],
                        }
                    ],
                },
            )
            [session] = await sessions(setup)
            assert (session["station"], session["evse"], session["connector"]) == ("One", 2, 1)
            assert (session["energy_wh"], session["power_w"]) == (1500, 9000)
            assert session["ended_at"] is None
            assert await sessions(setup, "&ongoing=true") == [session]
            await charger.call(
                "StopTransaction",
                {
                    "transactionId": number,
                    "meterStop": 7250,
                    "timestamp": "2026-12-23T10:20:00Z",
                    "reason": "EVDisconnected",
                },
            )
            [ended] = await sessions(setup)
            assert await sessions(setup, "&ongoing=true") == []
            assert (ended["energy_wh"], ended["power_w"]) == (2250, None)
            assert ended["ended_at"] == "2026-12-23T10:20:00Z"
            assert ended["stop_reason"] == "EVDisconnected"
            # The next one gets another number.
            later = start | {"timestamp": "2026-12-23T11:00:00Z"}
            assert (await charger.call("StartTransaction", later))["transactionId"] != number

    setup.run(scenario)


def test_a_security_event_in_1_6_is_acknowledged(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            event = {"type": "StartupOfTheDevice", "timestamp": "2026-12-23T10:20:00Z"}
            assert await Charger(socket).call("SecurityEventNotification", event) == {}

    setup.run(scenario)


def test_a_stop_of_an_unknown_session_is_acknowledged(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call(
                "StopTransaction",
                {"transactionId": 77, "meterStop": 1, "timestamp": "2026-12-23T10:20:00Z"},
            )
            assert await sessions(setup) == []

    setup.run(scenario)


def test_the_meter_at_the_start_counts_when_the_clock_is_set_back_in_2_0_1(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect("ocpp2.0.1") as socket:
            charger = Charger(socket)
            reports = [("Started", 30, 1000), ("Updated", 10, 1400), ("Ended", 15, 1900)]
            for number, (kind, minute, wh) in enumerate(reports):
                at = f"2026-12-23T10:{minute}:00Z"
                event = {
                    "eventType": kind,
                    "timestamp": at,
                    "triggerReason": "MeterValuePeriodic",
                    "seqNo": number,
                    "transactionInfo": {"transactionId": "tx-1"},
                    "evse": {"id": 1, "connectorId": 1},
                    "meterValue": [{"timestamp": at, "sampledValue": [{"value": wh}]}],
                }
                await charger.call("TransactionEvent", event)

    setup.run(scenario)
    [session] = asyncio.run(sessions(setup))
    assert session["energy_wh"] == 900


def test_a_charging_session_in_2_0_1(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect("ocpp2.0.1") as socket:
            charger = Charger(socket)

            async def event(kind: str, minute: int, wh: float, **more: Any) -> Any:
                info = {"transactionId": "tx-1"} | more.pop("info", {})
                return await charger.call(
                    "TransactionEvent",
                    {
                        "eventType": kind,
                        "timestamp": f"2026-12-23T10:{minute:02}:00Z",
                        "triggerReason": "MeterValuePeriodic",
                        "seqNo": minute,
                        "transactionInfo": info,
                        "meterValue": [
                            {
                                "timestamp": f"2026-12-23T10:{minute:02}:00Z",
                                "sampledValue": [
                                    {"value": wh},
                                    {"value": 40.5, "measurand": "SoC", "location": "EV"},
                                ],
                            }
                        ],
                    }
                    | more,
                )

            async def connector(status: str) -> None:
                await charger.call(
                    "StatusNotification",
                    {
                        "timestamp": "2026-12-23T10:00:00Z",
                        "evseId": 1,
                        "connectorId": 1,
                        "connectorStatus": status,
                    },
                )

            async def shown() -> str:
                return str((await setup.shown())["connectors"][0]["status"])

            await connector("Available")
            token = {"idToken": "04A1", "type": "ISO14443"}
            started = await event(
                "Started",
                1,
                100,
                evse={"id": 1, "connectorId": 1},
                idToken=token,
                info={"chargingState": "Charging"},
            )
            assert started["idTokenInfo"]["status"] == "Accepted"
            assert await shown() == "charging"
            # It says less than we know.
            await connector("Occupied")
            assert await shown() == "charging"

            assert await event("Updated", 5, 1100.5, info={"chargingState": "SuspendedEV"}) == {}
            assert await shown() == "suspended_by_car"
            [session] = await sessions(setup)
            assert (session["energy_wh"], session["soc"]) == (1000.5, 40.5)

            await event("Ended", 9, 2100, info={"stoppedReason": "EVDisconnected"})
            assert await shown() == "finishing"
            await connector("Available")
            await event("Ended", 9, 2100, info={"stoppedReason": "EVDisconnected"})
            assert await shown() == "available"
            [ended] = await sessions(setup)
            assert (ended["energy_wh"], ended["stop_reason"]) == (2000, "EVDisconnected")
            assert ended["started_at"] == "2026-12-23T10:01:00Z"

    setup.run(scenario)


def test_sessions_come_in_pages(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            for hour in (8, 9, 10):
                await Charger(socket).call(
                    "StartTransaction",
                    {
                        "connectorId": 1,
                        "idTag": "04A1",
                        "meterStart": hour,
                        "timestamp": f"2026-12-23T{hour:02}:00:00Z",
                    },
                )

    setup.run(scenario)
    path = f"{setup.base}/charging-sessions?limit=2"
    first = setup.api.call("GET", path, token=setup.token)[1]
    second = setup.api.call("GET", f"{path}&before={first[-1]['id']}", token=setup.token)[1]
    assert [s["started_at"][11:13] for s in first + second] == ["10", "09", "08"]
    site = setup.station["site_id"]
    assert setup.api.call("GET", f"{path}&site_id={site}", token=setup.token)[1] == first
    other = setup.station["id"]
    assert setup.api.call("GET", f"{path}&site_id={other}", token=setup.token)[1] == []


def test_card_numbers_stay_out_of_the_log(setup: Setup, caplog: pytest.LogCaptureFixture) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            for message in (
                '[2,"a","Authorize",{"idTag":"SECRET-CARD","x":1}]',
                '[2,"b","StartTransaction",{"connectorId":1,"idTag":"SECRET-CARD",'
                '"meterStart":1,"timestamp":"not a time"}]',
            ):
                assert (await charger.say(message))[0] == 4
            await socket.send('{"SECRET-CARD"}')
            await charger.call("Heartbeat", {})

    setup.run(scenario)
    assert "message from a station" in caplog.text
    assert "SECRET-CARD" not in caplog.text


async def tell(setup: Setup, want: int = 202, **command: Any) -> dict[str, Any]:
    path = f"{setup.base}/stations/{setup.station['id']}/commands"
    status, answer = await asyncio.to_thread(setup.api.call, "POST", path, command, setup.token)
    assert status == want, answer
    return dict(answer)


async def outcome(setup: Setup, command: dict[str, Any]) -> tuple[str, str | None]:
    path = f"{setup.base}/stations/{setup.station['id']}/commands/{command['id']}"
    while True:
        _, now = await asyncio.to_thread(setup.api.call, "GET", path, None, setup.token)
        if now["status"] not in {"waiting", "sent"}:
            return now["status"], now["answer"]
        await asyncio.sleep(0.02)


async def obey(charger: Charger, status: str) -> tuple[str, dict[str, Any]]:
    """Receives a command, answers it with the status, and returns what it was."""
    kind, unique_id, action, payload = json.loads(await charger.socket.recv())
    assert kind == 2
    await charger.socket.send(json.dumps([3, unique_id, {"status": status}]))
    return action, payload


async def start_session(charger: Charger, version: str) -> None:
    if version == "ocpp1.6":
        await charger.call(
            "StartTransaction",
            {
                "connectorId": 1,
                "idTag": "04A1",
                "meterStart": 0,
                "timestamp": "2026-12-23T10:00:00Z",
            },
        )
    else:
        await charger.call(
            "TransactionEvent",
            {
                "eventType": "Started",
                "timestamp": "2026-12-23T10:00:00Z",
                "triggerReason": "CablePluggedIn",
                "seqNo": 0,
                "transactionInfo": {"transactionId": "tx-1"},
                "evse": {"id": 1, "connectorId": 1},
            },
        )


@pytest.mark.parametrize(
    ("version", "requests"),
    [
        (
            "ocpp1.6",
            [
                ("RemoteStartTransaction", {"idTag": CARD, "connectorId": 2}),
                ("UnlockConnector", {"connectorId": 2}),
                ("Reset", {"type": "Soft"}),
                ("Reset", {"type": "Hard"}),
                ("ChangeAvailability", {"connectorId": 0, "type": "Inoperative"}),
                ("ChangeAvailability", {"connectorId": 2, "type": "Operative"}),
            ],
        ),
        (
            "ocpp2.0.1",
            [
                (
                    "RequestStartTransaction",
                    {"idToken": {"idToken": CARD, "type": "Central"}, "evseId": 2},
                ),
                ("UnlockConnector", {"evseId": 2, "connectorId": 1}),
                ("Reset", {"type": "OnIdle"}),
                ("Reset", {"type": "Immediate"}),
                ("ChangeAvailability", {"operationalStatus": "Inoperative"}),
                ("ChangeAvailability", {"operationalStatus": "Operative", "evse": {"id": 2}}),
            ],
        ),
    ],
)
def test_commands_reach_the_station(
    setup: Setup, version: str, requests: list[tuple[str, dict[str, Any]]]
) -> None:
    commands: list[dict[str, Any]] = [
        {"kind": "start", "evse": 2},
        {"kind": "unlock", "evse": 2},
        {"kind": "restart"},
        {"kind": "restart", "at_once": True},
        {"kind": "set_availability", "available": False},
        {"kind": "set_availability", "available": True, "evse": 2},
    ]

    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            for command, (action, payload) in zip(commands, requests, strict=True):
                word = "Unlocked" if action == "UnlockConnector" else "Accepted"
                given = await tell(setup, **command)
                got_action, got = await obey(charger, word)
                got.pop("remoteStartId", None)
                # Each command to start has a number of its own in place of a card's.
                number = given["id"].replace("-", "")[-20:].upper()
                assert (got_action, json.dumps(got)) == (
                    action,
                    json.dumps(payload).replace(CARD, number),
                )
                assert await outcome(setup, given) == ("accepted", word)

    setup.run(scenario)


@pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
def test_stopping_a_session(setup: Setup, version: str) -> None:
    async def scenario() -> None:
        async with setup.connect(version) as socket:
            charger = Charger(socket)
            await start_session(charger, version)
            [session] = await sessions(setup)
            given = await tell(setup, kind="stop", session_id=session["id"])
            action, payload = await obey(charger, "Accepted")
            assert (action, payload) == (
                ("RemoteStopTransaction", {"transactionId": 1})
                if version == "ocpp1.6"
                else ("RequestStopTransaction", {"transactionId": "tx-1"})
            )
            assert await outcome(setup, given) == ("accepted", "Accepted")
            # Only what is going on can be stopped.
            other = await tell(setup, 409, kind="stop", session_id=setup.station["id"])
            assert other["code"] == "session_over"

    setup.run(scenario)


def test_what_a_station_may_say_to_a_command(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            for answer, want in (
                ([3, {"status": "Rejected"}], ("rejected", "Rejected")),
                ([4, "NotSupported", "", {}], ("not_supported", "NotSupported")),
                ([4, "NotImplemented", "", {}], ("not_supported", "NotImplemented")),
                ([4, "InternalError", "", {}], ("rejected", "InternalError")),
            ):
                given = await tell(setup, kind="restart")
                unique_id = json.loads(await socket.recv())[1]
                await socket.send(json.dumps([answer[0], unique_id, *answer[1:]]))
                assert await outcome(setup, given) == want
            given = await tell(setup, kind="restart")
            await socket.recv()
        assert await outcome(setup, given) == ("unanswered", None)

    setup.run(scenario)


def test_a_station_that_is_away_gets_no_commands(setup: Setup) -> None:
    async def scenario() -> None:
        assert (await tell(setup, 409, kind="restart"))["code"] == "station_offline"

    setup.run(scenario)


def test_a_command_is_sent_once_and_not_too_late(setup: Setup) -> None:
    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("Heartbeat", {})
            given = await tell(setup, kind="restart")
            await obey(charger, "Accepted")
            await outcome(setup, given)
            with setup.owner.begin() as db:
                old = db.scalar(
                    text(
                        "INSERT INTO station_commands"
                        " (organisation_id, station_id, command, created_at)"
                        " SELECT organisation_id, station_id, command, now() - interval '1 minute'"
                        " FROM station_commands RETURNING id::text"
                    )
                )
                for command in (given["id"], old):
                    payload = f"{setup.base.split('/')[-1]} {setup.station['id']} {command}"
                    db.execute(text("SELECT pg_notify('station_commands', :p)"), {"p": payload})
            assert old
            assert await outcome(setup, {"id": old}) == ("unanswered", None)
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(socket.recv(), 0.5)

    setup.run(scenario)


def test_only_the_newest_connection_gets_the_commands(setup: Setup) -> None:
    async def scenario() -> None:
        # The gateways don't know of each other. Both hear of every command.
        async with (
            gateway(setup.settings, "127.0.0.1", 0) as other,
            setup.connect() as old,
        ):
            await Charger(old).call("Heartbeat", {})
            setup.port = port_of(other)
            async with setup.connect() as new:
                await Charger(new).call("Heartbeat", {})
                for _ in range(8):
                    given = await tell(setup, kind="restart")
                    await obey(Charger(new), "Accepted")
                    assert await outcome(setup, given) == ("accepted", "Accepted")

    setup.run(scenario)


def test_stations_of_a_gateway_that_is_gone_are_not_connected(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gateways, "PATIENCE", 0.2)

    def look(lookout: list[gateways.Lookout]) -> None:
        async def work(sessions: Sessions) -> None:
            if not lookout:
                lookout.append(gateways.Lookout(sessions))
            await lookout[0].look()

        setup.api.in_server(work)

    async def scenario() -> None:
        async with setup.connect() as socket:
            await Charger(socket).call("Heartbeat", {})
            lookout: list[gateways.Lookout] = []
            await asyncio.to_thread(look, lookout)
            assert (await setup.shown())["online"]
            # It gives signs every three seconds, so it looks as if it had stopped.
            await asyncio.sleep(0.3)
            await asyncio.to_thread(look, lookout)
            assert not (await setup.shown())["online"]
            # It was only slow. The station has to connect again, so that nobody else has it.
            await socket.send('[2,"z","Heartbeat",{}]')
            with pytest.raises(ConnectionClosed) as closed:
                await socket.recv()
            assert closed.value.rcvd and closed.value.rcvd.code == 1008

    setup.run(scenario)
    with setup.owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM gateways")) == 0


def test_a_busy_gateway_still_gives_signs_of_life(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    engines = []

    def noted(*arguments: Any, **options: Any) -> AsyncEngine:
        engines.append(database.connect(*arguments, **options))
        return engines[-1]

    monkeypatch.setattr(server, "connect", noted)
    monkeypatch.setattr(gateways, "EVERY", 0.05)

    def seen_at() -> Any:
        with setup.owner.connect() as db:
            return db.scalar(text("SELECT max(seen_at) FROM gateways"))

    async def scenario() -> None:
        # Reports take every connection there is: 5, and 10 more when it is busy.
        taken = [await engines[0].connect() for _ in range(15)]
        await asyncio.sleep(0.2)
        before = seen_at()
        await asyncio.sleep(0.3)
        assert seen_at() > before
        for connection in taken:
            await connection.close()

    setup.run(scenario)


def test_what_only_2_1_can_say(setup: Setup) -> None:
    """A car that also gives power back, and a longer number than 2.0.1 allows."""
    event = {
        "eventType": "Started",
        "timestamp": "2026-12-23T10:00:00Z",
        "triggerReason": "OperationModeChanged",
        "seqNo": 0,
        "transactionInfo": {"transactionId": "tx-1", "operationMode": "CentralSetpoint"},
        "evse": {"id": 1, "connectorId": 1},
        "idToken": {"idToken": "04A1" + "0" * 60, "type": "ISO14443"},
    }

    async def scenario() -> None:
        async with setup.connect("ocpp2.1") as socket:
            answer = await Charger(socket).call("TransactionEvent", event)
            assert answer["idTokenInfo"]["status"] == "Unknown"
            assert len(await sessions(setup)) == 1
        async with setup.connect("ocpp2.0.1") as socket:
            kind, *_ = await Charger(socket).say([2, "m-2", "TransactionEvent", event])
            assert kind == 4

    setup.run(scenario)
