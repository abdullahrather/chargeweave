"""A partner's driver holds the card to a station."""

import asyncio
from collections.abc import Mapping
from typing import Any

import pytest
from cryptography.fernet import Fernet
from pydantic import PostgresDsn, SecretStr
from sqlalchemy import Engine, text

from chargeweave.config import Settings
from chargeweave.gateway import visitors
from chargeweave.gateway.server import gateway, port_of
from chargeweave.roaming.outside import NONE, PartnerError, Refused

from .conftest import Api
from .test_gateway import BOOT_16, BOOT_201, Charger, Setup

VERSIONS = pytest.mark.parametrize("version", ["ocpp1.6", "ocpp2.0.1", "ocpp2.1"])
START, END = "2026-12-23T10:00:00Z", "2026-12-23T11:00:00Z"


class Friend:
    """The partner, and the station that its driver stands at."""

    def __init__(self, api: Api, owner: Engine, database_url: str) -> None:
        self.api, self.owner = api, owner
        token = api.account("mira@example.com")
        self.base = f"/organisations/{api.organisation(token)}"
        self.token = token
        site = api.post(f"{self.base}/sites", 201, token, name="Harbour", address="Kiel")["id"]
        self.site = site
        station = api.post(
            f"{self.base}/sites/{site}/stations", 201, token, name="One", identity="CW-1"
        )
        key = Fernet.generate_key()
        with owner.begin() as db:
            db.execute(
                text(
                    "UPDATE stations SET plug = 'type_2', kilowatts = 22;"
                    " UPDATE organisations SET roaming_country = 'DE', roaming_party = 'ONE';"
                    " UPDATE sites SET latitude = 54, longitude = 10, roaming_address ="
                    ' \'{"street": "Quay 1", "postal_code": "24103", "city": "Kiel",'
                    ' "country": "DEU"}\''
                )
            )
            db.execute(
                text(
                    "INSERT INTO partners (organisation_id, name, state, token_hash, their_token,"
                    " versions_url, version, connected_at, endpoints)"
                    " SELECT id, 'Two', 'connected', 'x', :theirs, 'x', '2.2.1', now(), '[{"
                    '"identifier": "tokens", "role": "SENDER",'
                    ' "url": "https://two.example/tokens/"}]\' FROM organisations'
                ),
                {"theirs": Fernet(key).encrypt(b"theirs")},
            )
        settings = Settings(
            database_url=PostgresDsn(database_url), secrets_key=SecretStr(key.decode())
        )
        self.setup = Setup(api, owner, token, self.base, station, settings)
        self.says: Any = {"allowed": "ALLOWED", "authorization_reference": "yes-1"}
        self.asked: list[tuple[str, Any]] = []
        self.headers: Mapping[str, str] = {}

    async def ask(
        self, method: str, url: str, token: str, body: Any, headers: Mapping[str, str] = NONE
    ) -> Any:
        assert (method, token) == ("POST", "theirs")
        self.asked.append((url, body))
        self.headers = headers
        if isinstance(self.says, Exception):
            raise self.says
        if self.says == "nothing":
            await asyncio.sleep(60)
        return self.says

    def card(self, whitelist: str, *, valid: bool = True, kind: str = "RFID") -> None:
        with self.owner.begin() as db:
            db.execute(
                text(
                    "INSERT INTO partner_tokens (organisation_id, partner_id, country_code,"
                    " party_id, type, uid, valid, whitelist, body, changed_at)"
                    " SELECT organisation_id, id, 'DE', 'TWO', :kind, 'CAFE', :valid, :whitelist,"
                    ' \'{"contract_id": "DE-TWO-1"}\', now() FROM partners'
                    " ON CONFLICT (organisation_id, partner_id, country_code, party_id, type, uid)"
                    " DO UPDATE SET valid = excluded.valid, whitelist = excluded.whitelist"
                ),
                {"kind": kind, "valid": valid, "whitelist": whitelist},
            )

    def sql(self, statement: str) -> None:
        with self.owner.begin() as db:
            db.execute(text(statement))

    def given(self) -> list[tuple[Any, ...]]:
        """Each yes with how many sessions it was for."""
        with self.owner.connect() as db:
            found = db.execute(
                text(
                    "SELECT method, reference, contract_id, (SELECT count(*) FROM"
                    " charging_sessions WHERE partner_permission_id = partner_permissions.id)"
                    " FROM partner_permissions ORDER BY id"
                )
            )
            return [tuple(row) for row in found]

    def at_the_station(self, version: str, *steps: str) -> list[str]:
        """What the station is told at each step."""
        answers: list[str] = []

        async def main() -> None:
            async with (
                gateway(self.setup.settings, "127.0.0.1", 0, self.ask) as server,
                asyncio.timeout(20),
            ):
                self.setup.port = port_of(server)
                async with self.setup.connect(version) as socket:
                    charger = Charger(socket)
                    boot = BOOT_16 if version == "ocpp1.6" else BOOT_201
                    await charger.call("BootNotification", boot)
                    for step in steps:
                        call = _step_16 if version == "ocpp1.6" else _step_201
                        answers.append(await call(charger, step))

        asyncio.run(main())
        return answers

    def holds_it_there(self) -> str:
        [answer] = self.at_the_station("ocpp2.0.1", "card")
        return answer


async def _step_16(charger: Charger, step: str) -> str:
    if step == "card":
        answer = await charger.call("Authorize", {"idTag": "cafe"})
    elif step.startswith("start"):
        evse = int(step.partition(" ")[2] or 1)
        answer = await charger.call(
            "StartTransaction",
            {"connectorId": evse, "idTag": "cafe", "meterStart": 0, "timestamp": START},
        )
    else:
        await charger.call(
            "StopTransaction",
            {"transactionId": 1, "idTag": "cafe", "meterStop": 9, "timestamp": END},
        )
        return ""
    return str(answer["idTagInfo"]["status"])


async def _step_201(charger: Charger, step: str) -> str:
    card = {"idToken": "cafe", "type": "ISO14443"}
    if step == "card":
        answer = await charger.call("Authorize", {"idToken": card})
        return str(answer["idTokenInfo"]["status"])
    evse = int(step.partition(" ")[2] or 1)
    started = step.startswith("start")
    answer = await charger.call(
        "TransactionEvent",
        {
            "eventType": "Started" if started else "Ended",
            "timestamp": START if started else END,
            "triggerReason": "Authorized" if started else "StopAuthorized",
            "seqNo": 0 if started else 1,
            "transactionInfo": {"transactionId": f"tx-{evse}"},
            "evse": {"id": evse, "connectorId": 1},
            "idToken": card,
        },
    )
    return str(answer["idTokenInfo"]["status"])


@pytest.fixture
def friend(api: Api, owner: Engine, database_url: str) -> Friend:
    return Friend(api, owner, database_url)


@VERSIONS
def test_the_partner_is_asked_once_for_a_session(friend: Friend, version: str) -> None:
    friend.card("NEVER")
    friend.sql(
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
        " SELECT organisation_id, id, 1, 1, 'available' FROM stations"
    )
    said = friend.at_the_station(version, "card", "card", "start", "stop")
    assert set(said) <= {"Accepted", ""}
    [(url, body)] = friend.asked
    assert url == "https://two.example/tokens/CAFE/authorize?type=RFID"
    assert (body["location_id"], len(body["evse_uids"])) == (friend.site, 1)
    assert friend.headers["OCPI-to-party-id"] == "TWO"
    assert friend.given() == [("AUTH_REQUEST", "yes-1", "DE-TWO-1", 1)]


def test_the_place_is_kept_as_it_was(friend: Friend) -> None:
    friend.card("ALWAYS")
    friend.holds_it_there()
    friend.sql("UPDATE sites SET name = 'Elsewhere'")
    with friend.owner.connect() as db:
        [place] = db.scalars(text("SELECT place FROM partner_permissions"))
    assert place.pop("number").startswith("DE*ONE*E")
    assert place == {
        "location": {
            "id": friend.site,
            "name": "Harbour",
            "address": "Quay 1",
            "postal_code": "24103",
            "city": "Kiel",
            "country": "DEU",
            "coordinates": {"latitude": "54.000000", "longitude": "10.000000"},
        },
        "plug": "type_2",
        "kilowatts": "22.0",
    }


@VERSIONS
def test_a_start_without_asking_first(friend: Friend, version: str) -> None:
    friend.card("NEVER")
    assert friend.at_the_station(version, "start", "start") == ["Accepted", "Accepted"]
    assert len(friend.asked) == 1
    assert friend.given() == [("AUTH_REQUEST", "yes-1", "DE-TWO-1", 1)]


@VERSIONS
def test_every_session_has_a_yes_of_its_own(friend: Friend, version: str) -> None:
    friend.card("NEVER")
    friend.at_the_station(version, "card", "start", "start 2")
    assert [row[-1] for row in friend.given()] == [1, 1]
    # And after the first is over, another one begins.
    friend.sql("UPDATE charging_sessions SET ended_at = now()")
    friend.at_the_station(version, "card")
    assert (len(friend.asked), len(friend.given())) == (3, 3)


def test_a_yes_is_not_good_for_ever(friend: Friend) -> None:
    friend.card("NEVER")
    friend.holds_it_there()
    friend.sql("UPDATE partner_permissions SET given_at = now() - interval '16 minutes'")
    friend.says = {"allowed": "NO_CREDIT"}
    assert friend.holds_it_there() == "Unknown"
    # What nobody used goes away with the next yes.
    friend.sql("UPDATE partner_permissions SET given_at = now() - interval '2 days'")
    friend.says = {"allowed": "ALLOWED"}
    assert friend.holds_it_there() == "Accepted"
    assert friend.given() == [("AUTH_REQUEST", None, "DE-TWO-1", 0)]


def test_a_start_that_is_told_later(friend: Friend) -> None:
    friend.card("NEVER")
    friend.holds_it_there()
    friend.sql("UPDATE partner_permissions SET given_at = now() - interval '3 hours'")
    friend.says = PartnerError("can't be reached")
    # By the station's clock it was long ago.
    assert friend.at_the_station("ocpp2.0.1", "start") == ["Accepted"]
    assert friend.given() == [("AUTH_REQUEST", "yes-1", "DE-TWO-1", 1)]


@pytest.mark.parametrize("whitelist", ["ALWAYS", "ALLOWED"])
def test_a_token_that_we_may_judge_ourselves(friend: Friend, whitelist: str) -> None:
    friend.card(whitelist)
    assert friend.at_the_station("ocpp2.0.1", "card", "start") == ["Accepted", "Accepted"]
    assert friend.given() == [("WHITELIST", None, "DE-TWO-1", 1)]
    # Taken back, but whoever charges may stop.
    friend.card(whitelist, valid=False)
    assert friend.holds_it_there() == "Accepted"
    friend.sql("UPDATE charging_sessions SET ended_at = now()")
    assert friend.holds_it_there() == "Blocked"
    assert friend.asked == []


@pytest.mark.parametrize(
    ("whitelist", "valid", "says", "verdict"),
    [
        ("ALLOWED_OFFLINE", True, PartnerError("away"), "Accepted"),
        ("ALLOWED_OFFLINE", True, "nothing", "Accepted"),
        ("ALLOWED_OFFLINE", True, {"allowed": "MAYBE"}, "Accepted"),
        ("ALLOWED_OFFLINE", False, PartnerError("away"), "Blocked"),
        ("ALLOWED_OFFLINE", True, Refused("404"), "Unknown"),
        ("ALLOWED_OFFLINE", True, {"allowed": "BLOCKED"}, "Blocked"),
        # What we have saved may be old.
        ("ALLOWED_OFFLINE", False, {"allowed": "ALLOWED"}, "Accepted"),
        ("NEVER", True, PartnerError("away"), "Unknown"),
        ("NEVER", True, {"allowed": "EXPIRED"}, "Expired"),
        ("NEVER", True, {"allowed": "NOT_ALLOWED"}, "Unknown"),
        ("NEVER", True, {"allowed": "ALLOWED", "location": {"evse_uids": []}}, "Accepted"),
    ],
)
def test_what_the_partner_says(
    friend: Friend,
    monkeypatch: pytest.MonkeyPatch,
    whitelist: str,
    valid: bool,
    says: Any,
    verdict: str,
) -> None:
    monkeypatch.setattr(visitors, "PATIENCE", 0.2)
    friend.card(whitelist, valid=valid)
    friend.says = says
    assert friend.holds_it_there() == verdict
    assert len(friend.given()) == (verdict == "Accepted")


def test_only_some_charging_points_are_allowed(friend: Friend) -> None:
    friend.card("NEVER")
    friend.says = {"allowed": "ALLOWED", "location": {"evse_uids": ["another"]}}
    assert friend.at_the_station("ocpp2.0.1", "start") == ["Unknown"]
    uid = friend.asked[0][1]["evse_uids"][0]
    friend.says["location"]["evse_uids"].append(uid.upper())
    assert friend.at_the_station("ocpp2.0.1", "start") == ["Accepted"]


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE sites SET roaming_address = NULL",
        "UPDATE sites SET latitude = NULL, longitude = NULL",
        "UPDATE stations SET plug = NULL, kilowatts = NULL",
        "UPDATE partners SET state = 'ended', token_hash = NULL, their_token = NULL",
        "UPDATE partner_tokens SET type = 'APP_USER'",
    ],
)
def test_who_is_no_visitor(friend: Friend, change: str) -> None:
    friend.card("ALWAYS")
    friend.sql(change)
    assert friend.holds_it_there() == "Unknown"
    assert friend.given() == []


def test_where_everybody_may_charge_the_partner_still_pays(friend: Friend) -> None:
    friend.sql("UPDATE organisations SET accept_unknown_cards = true")
    friend.card("ALWAYS")
    assert friend.holds_it_there() == "Accepted"
    assert len(friend.given()) == 1
    friend.card("ALWAYS", valid=False)
    assert friend.holds_it_there() == "Accepted"
    assert len(friend.given()) == 1


def test_our_own_card_comes_first(friend: Friend) -> None:
    friend.card("ALWAYS")
    friend.api.post(f"{friend.base}/cards", 201, friend.token, number="CAFE", label="Van")
    # As if the station had it already.
    friend.sql("UPDATE stations SET cards_version = 1")
    assert friend.holds_it_there() == "Accepted"
    assert friend.given() == []


def test_a_deleted_partner_leaves_what_it_allowed(friend: Friend) -> None:
    friend.card("ALWAYS")
    friend.at_the_station("ocpp2.0.1", "start")
    friend.sql("DELETE FROM partners")
    assert friend.given() == [("WHITELIST", None, "DE-TWO-1", 1)]
    friend.sql("DELETE FROM stations")
    assert friend.given() == []
