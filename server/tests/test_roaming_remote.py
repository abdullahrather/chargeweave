"""Partners start and stop charging for their drivers."""

import asyncio
import base64
from collections.abc import Mapping
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.outside import NONE, PartnerError
from chargeweave.roaming.remote import Answerer

from .conftest import Api
from .test_gateway import BOOT_16, BOOT_201, Charger, Setup, obey, setup

__all__ = ["setup"]

VERSIONS = pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
TOKEN = {
    "country_code": "DE",
    "party_id": "TWO",
    "uid": "driver-7",
    "type": "APP_USER",
    "contract_id": "DE-TWO-7",
    "issuer": "Two",
    "valid": True,
    "whitelist": "NEVER",
    "last_updated": "2027-01-02T00:00:00Z",
}
URL = "https://two.example/answers/1"


class Partner:
    def __init__(self, setup: Setup) -> None:
        self.setup, self.api, self.owner = setup, setup.api, setup.owner
        self.roaming = self.api._app.state.roaming
        self.heard: list[tuple[str, Any]] = []
        self.down = False
        address = '{"street": "Quay 1", "postal_code": "24103", "city": "Kiel", "country": "DEU"}'
        self.sql(
            "UPDATE organisations SET roaming_country = 'DE', roaming_party = 'ONE'",
        )
        self.sql(
            "UPDATE sites SET latitude = 54, longitude = 10,"
            " roaming_address = CAST(:address AS jsonb)",
            address=address,
        )
        self.sql("UPDATE stations SET plug = 'type_2', kilowatts = 22")
        self.sql(
            "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
            " SELECT organisation_id, id, evse, 1, 'available' FROM stations,"
            " generate_series(1, 2) AS evse"
        )
        for name in ("Two", "Three"):
            self.sql(
                "INSERT INTO partners (organisation_id, name, state, token_hash, their_token,"
                " versions_url, version, connected_at, roles)"
                " SELECT id, CAST(:name AS text), 'connected', sha256(CAST(:name AS bytea)),"
                " :theirs, 'x', '2.2.1', now(), CAST(:roles AS jsonb) FROM organisations",
                name=name,
                theirs=self.roaming.seal("theirs"),
                roles='[{"role": "EMSP", "country_code": "DE", "party_id": "TWO"}]',
            )

    def sql(self, statement: str, **values: Any) -> None:
        with self.owner.begin() as db:
            db.execute(text(statement), values)

    def rows(self, query: str) -> list[tuple[Any, ...]]:
        with self.owner.connect() as db:
            return [tuple(row) for row in db.execute(text(query))]

    def send(self, method: str, path: str, body: Any = None, name: str = "Two") -> Any:
        shown = base64.b64encode(name.encode()).decode()
        answer = self.api._client.request(
            method,
            f"/ocpi/2.2.1/{path}",
            headers={"Authorization": f"Token {shown}"},
            json=body,
        )
        assert answer.status_code == 200, answer.text
        return answer.json()

    def command(self, command: str, name: str = "Two", **body: Any) -> str:
        said = self.send("POST", f"commands/{command}", {"response_url": URL, **body}, name)
        return str(said["data"]["result"])

    def evses(self) -> tuple[str, list[str]]:
        [location] = self.send("GET", "locations")["data"]
        return location["id"], [evse["uid"] for evse in location["evses"]]

    async def ask(
        self, method: str, url: str, token: str, body: Any, headers: Mapping[str, str] = NONE
    ) -> None:
        assert (method, token, headers["OCPI-to-party-id"]) == ("POST", "theirs", "TWO")
        if self.down:
            raise PartnerError("can't be reached")
        self.heard.append((url, body))

    def answers(self) -> list[tuple[str, Any]]:
        self.heard = []
        portal = self.api._client.portal
        assert portal
        portal.call(Answerer(self.api._app.state.sessions, self.roaming).go_on)
        return self.heard

    async def answered(self) -> list[tuple[str, Any]]:
        """Once the gateway has written down what the station said."""
        for _ in range(200):
            if heard := await asyncio.to_thread(self.answers):
                return heard
            await asyncio.sleep(0.02)
        return []


@pytest.fixture
def partner(setup: Setup, monkeypatch: pytest.MonkeyPatch) -> Partner:
    partner = Partner(setup)
    monkeypatch.setattr(partner.roaming, "ask", partner.ask)
    return partner


async def start(charger: Charger, version: str, number: str) -> Any:
    if version == "ocpp1.6":
        return await charger.call(
            "StartTransaction",
            {
                "connectorId": 2,
                "idTag": number,
                "meterStart": 0,
                "timestamp": "2026-12-23T10:00:00Z",
            },
        )
    return await charger.call(
        "TransactionEvent",
        {
            "eventType": "Started",
            "timestamp": "2026-12-23T10:00:00Z",
            "triggerReason": "RemoteStart",
            "seqNo": 0,
            "transactionInfo": {"transactionId": "tx-1"},
            "evse": {"id": 2, "connectorId": 1},
            "idToken": {"idToken": number, "type": "Central"},
        },
    )


@VERSIONS
def test_from_the_start_to_the_stop(partner: Partner, version: str) -> None:
    location, [_, evse] = partner.evses()

    async def scenario() -> None:
        async with partner.setup.connect(version) as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16 if version == "ocpp1.6" else BOOT_201)

            async def told(command: str, **body: Any) -> str:
                return await asyncio.to_thread(partner.command, command, **body)

            wanted = {"token": TOKEN, "location_id": location, "evse_uid": evse.upper()}
            wanted["authorization_reference"] = "yes-1"
            assert await told("START_SESSION", **wanted) == "ACCEPTED"
            # Nothing before the station has answered.
            assert await asyncio.to_thread(partner.answers) == []
            _, payload = await obey(charger, "Accepted")
            number = payload["idTag"] if version == "ocpp1.6" else payload["idToken"]["idToken"]
            assert await partner.answered() == [(URL, {"result": "ACCEPTED"})]
            assert await asyncio.to_thread(partner.answers) == []

            answer = await start(charger, version, number)
            info = answer["idTagInfo"] if version == "ocpp1.6" else answer["idTokenInfo"]
            assert info["status"] == "Accepted"
            found = await asyncio.to_thread(partner.send, "GET", "sessions")
            [session] = found["data"]
            assert (session["auth_method"], session["authorization_reference"]) == (
                "COMMAND",
                "yes-1",
            )
            assert (session["cdr_token"]["uid"], session["cdr_token"]["type"]) == (
                "DRIVER-7",
                "APP_USER",
            )
            assert session["evse_uid"] == evse
            assert await told("START_SESSION", **wanted) == "REJECTED"

            ended = {"session_id": session["id"]}
            assert await told("STOP_SESSION", name="Three", **ended) == "UNKNOWN_SESSION"
            assert await told("STOP_SESSION", session_id="x") == "UNKNOWN_SESSION"
            assert await told("STOP_SESSION", **ended) == "ACCEPTED"
            await obey(charger, "Rejected")
            assert await partner.answered() == [(URL, {"result": "REJECTED"})]

            cable = {"location_id": location, "evse_uid": evse, "connector_id": "1"}
            # Somebody else's driver charges there.
            assert await told("UNLOCK_CONNECTOR", name="Three", **cable) == "REJECTED"
            assert await told("UNLOCK_CONNECTOR", **cable) == "ACCEPTED"
            await obey(charger, "Unlocked")
            assert await partner.answered() == [(URL, {"result": "ACCEPTED"})]
            partner.sql("UPDATE charging_sessions SET ended_at = now()")
            assert await told("STOP_SESSION", **ended) == "REJECTED"

    partner.setup.run(scenario)
    assert partner.rows("SELECT actor_id FROM audit_log WHERE action = 'station.commanded'") == [
        (None,),
        (None,),
        (None,),
    ]


def test_what_is_not_passed_on(partner: Partner) -> None:
    location, [evse, _] = partner.evses()
    here = {"location_id": location, "evse_uid": evse}
    # It isn't connected.
    assert partner.command("START_SESSION", token=TOKEN, **here) == "REJECTED"
    partner.sql("UPDATE stations SET connection_id = uuidv7(), last_seen_at = now()")
    other = {**TOKEN, "party_id": "ABC"}
    assert partner.command("START_SESSION", token=other, **here) == "REJECTED"
    for wrong in (
        {"location_id": location},
        {**here, "evse_uid": "x"},
        {**here, "location_id": "x"},
    ):
        assert partner.command("START_SESSION", token=TOKEN, **wrong) == "REJECTED"
    # Nobody has charged there yet.
    assert partner.command("UNLOCK_CONNECTOR", connector_id="1", **here) == "REJECTED"
    assert partner.command("RESERVE_NOW") == "NOT_SUPPORTED"
    assert partner.send("POST", "commands/STOP_SESSION", {"session_id": "x"})["status_code"] == 2001
    partner.sql("UPDATE sites SET roaming_address = NULL")
    assert partner.command("START_SESSION", token=TOKEN, **here) == "REJECTED"
    assert partner.rows("SELECT id FROM station_commands") == []


def test_a_station_that_says_nothing_and_a_partner_that_is_away(partner: Partner) -> None:
    location, [evse, _] = partner.evses()
    partner.sql("UPDATE stations SET connection_id = uuidv7(), last_seen_at = now()")
    here = {"location_id": location, "evse_uid": evse}
    assert partner.command("START_SESSION", token=TOKEN, **here) == "ACCEPTED"
    assert partner.answers() == []
    partner.sql("UPDATE station_commands SET created_at = now() - interval '31 seconds'")
    partner.down = True
    for failures in range(1, 5):
        assert partner.answers() == []
        [(known, given_up)] = partner.rows("SELECT failures, answered FROM partner_commands")
        assert (known, given_up) == (failures, failures == 4)
        partner.down = failures != 1
        if failures == 1:
            # Not right away.
            assert partner.answers() == []
            partner.sql("UPDATE partner_commands SET answer_at = now()")
            assert partner.answers() == [(URL, {"result": "TIMEOUT"})]
            partner.sql("UPDATE partner_commands SET answered = false")
            partner.down = True
        partner.sql("UPDATE partner_commands SET answer_at = now()")


def test_the_card_after_a_start_from_the_app(api: Api, owner: Engine, partner: Partner) -> None:
    location, [evse, _] = partner.evses()
    partner.sql("UPDATE stations SET connection_id = uuidv7(), last_seen_at = now()")
    card = {**TOKEN, "type": "RFID", "uid": "CAFE"}
    here = {"location_id": location, "evse_uid": evse}
    assert partner.command("START_SESSION", token=card, **here) == "ACCEPTED"
    partner.send("PUT", "tokens/DE/TWO/CAFE", card)

    async def scenario() -> None:
        async with partner.setup.connect() as socket:
            answer = await Charger(socket).call("Authorize", {"idTag": "CAFE"})
            # The gateway has no key here, so it couldn't have asked.
            assert answer["idTagInfo"]["status"] == "Accepted"

    partner.setup.run(scenario)
