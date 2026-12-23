"""The gateway, with stations that speak OCPP to it over real connections."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import PostgresDsn
from sqlalchemy import Engine, text
from websockets import ConnectionClosed, InvalidStatus, Subprotocol
from websockets.asyncio.client import ClientConnection, connect
from websockets.headers import build_authorization_basic

from chargeweave.background import clean_up
from chargeweave.config import Settings
from chargeweave.gateway.server import gateway, port_of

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
    site = api.post(f"{base}/sites", 201, token, name="Harbour", address="")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, token, name="One", identity="CW-1")
    settings = Settings(database_url=PostgresDsn(database_url))
    return Setup(api, owner, token, base, station, settings)


@pytest.mark.parametrize(
    ("offered", "version", "boot"),
    [
        ("ocpp1.6", "1.6", BOOT_16),
        ("ocpp2.0.1", "2.0.1", BOOT_201),
        ("ocpp1.6 ocpp2.0.1", "2.0.1", BOOT_201),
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
