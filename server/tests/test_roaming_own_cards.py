"""Our cards at the stations of partners."""

import base64
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.fetching import Reader as TokenReader

from .conftest import Api
from .test_partners import Network, join
from .test_roaming_pull import Reader
from .test_roaming_push import Friend, friend

__all__ = ["friend"]


@pytest.fixture
def one(api: Api) -> Network:
    return Network(api, "mira@example.com", "ONE")


@pytest.fixture
def two(api: Api) -> Network:
    return Network(api, "jonas@example.com", "TWO")


@pytest.fixture
def reader(api: Api, owner: Engine, one: Network, two: Network) -> Reader:
    return Reader(api, owner, one, two)


def card(network: Network, number: str = "04a1b2c3", **more: Any) -> Any:
    body = {"number": number, "label": "Van 7", "at_partners": True, **more}
    return network.call("POST", "/cards", 201, **body)


def change(network: Network, card: Any, **more: Any) -> Any:
    names = ("label", "blocked", "expires_at", "vehicle_id", "at_partners")
    body = {**{name: card[name] for name in names}, **more}
    return network.call("PUT", f"/cards/{card['id']}", 200, **body)


def authorize(reader: Reader, uid: str, body: Any = None, *, want: int = 200) -> Any:
    shown = base64.b64encode(reader.token.encode()).decode()
    answer = reader.api._client.post(
        f"/ocpi/2.2.1/tokens/{uid}/authorize",
        headers={"Authorization": f"Token {shown}"},
        json=body,
    )
    assert answer.status_code == want, answer.text
    return answer.json()


def test_partners_see_only_the_cards_that_are_for_them(one: Network, reader: Reader) -> None:
    mine = card(one)
    card(one, "OTHER", at_partners=False)
    [token] = reader.get("/tokens")
    assert token.pop("contract_id").startswith("DE-ONE-C")
    assert token.pop("last_updated")
    assert token == {
        "country_code": "DE",
        "party_id": "ONE",
        "uid": "04A1B2C3",
        "type": "RFID",
        "issuer": "ONE",
        "valid": True,
        "whitelist": "ALLOWED_OFFLINE",
    }
    # A new label is none of their business.
    since = "/tokens?date_from=2020-01-01T00:00:00Z"
    before = reader.get(since)
    change(one, mine, label="Van 8")
    assert reader.get(since) == before

    change(one, mine, at_partners=False)
    assert reader.get("/tokens") == []
    [gone] = reader.get(since)
    assert (gone["uid"], gone["valid"]) == ("04A1B2C3", False)


def test_the_list_of_cards_for_partners(one: Network) -> None:
    card(one)
    card(one, "OTHER", at_partners=False)
    card(one, "OLD", expires_at="2020-01-01T00:00:00Z")
    card(one, "LATER", expires_at="2099-01-01T00:00:00Z")
    change(one, card(one, "LOST"), blocked=True)
    found = one.call("GET", "/cards?at_partners=true", 200)
    assert [one["number"] for one in found] == ["LATER", "04A1B2C3"]


def test_who_has_no_stations_gets_no_numbers(one: Network, reader: Reader, owner: Engine) -> None:
    card(one)
    with owner.begin() as db:
        db.execute(
            text(
                "UPDATE partners SET roles = jsonb_path_query_array(roles, '$[*] ?"
                ' (@.role == "EMSP")\')'
            )
        )
    assert reader.get("/tokens") == []


def test_a_partner_asks_whether_a_card_may_charge(
    one: Network, reader: Reader, owner: Engine
) -> None:
    mine = card(one, "04/A1")
    place = {"location_id": "harbour", "evse_uids": ["7"]}
    said = authorize(reader, "04/a1", place)["data"]
    assert (said["allowed"], said["location"]) == ("ALLOWED", place)
    [token] = reader.get("/tokens")
    assert said["token"]["contract_id"] == token["contract_id"]
    assert "location" not in authorize(reader, "04/A1")["data"]
    assert authorize(reader, "04/A1", {"evse_uids": 1})["status_code"] == 2001

    change(one, mine, blocked=True)
    said = authorize(reader, "04/A1")["data"]
    assert (said["allowed"], said["token"]["valid"]) == ("BLOCKED", False)
    change(one, mine)
    with owner.begin() as db:
        db.execute(text("UPDATE cards SET expires_at = now()"))
    assert authorize(reader, "04/A1")["data"]["allowed"] == "EXPIRED"


def test_other_cards_are_unknown(one: Network, two: Network, reader: Reader) -> None:
    card(one, "MINE", at_partners=False)
    card(two, "THEIRS")
    for uid in ("MINE", "THEIRS", "NOBODYS"):
        assert authorize(reader, uid, want=404)["status_code"] == 2004
    card(one, "SHARED")
    assert authorize(reader, "SHARED")["data"]["allowed"] == "ALLOWED"
    app = "/ocpi/2.2.1/tokens/SHARED/authorize?type=APP_USER"
    shown = base64.b64encode(reader.token.encode()).decode()
    answer = reader.api._client.post(app, headers={"Authorization": f"Token {shown}"})
    assert answer.status_code == 404


def test_partners_are_told_of_cards(one: Network, friend: Friend) -> None:
    friend.change(
        "UPDATE partners SET endpoints = endpoints || CAST(:more AS jsonb) WHERE name = 'Two'",
        more='[{"identifier": "tokens", "role": "RECEIVER",'
        ' "url": "https://friend.example/tokens"}]',
    )
    mine = card(one, "04/A1")
    [(method, path, token)] = friend.told()
    assert (method, path) == ("PUT", "tokens/DE/ONE/04%2FA1?type=RFID")
    assert token["valid"] is True
    assert friend.told() == []
    change(one, mine, blocked=True)
    [(_, _, token)] = friend.told()
    assert token["valid"] is False
    change(one, mine)
    # One that runs out is told of as well, though nobody changed anything.
    friend.told()
    friend.change("UPDATE cards SET expires_at = now()")
    [(_, _, token)] = friend.told()
    assert token["valid"] is False
    friend.change("UPDATE cards SET expires_at = NULL")
    friend.told()
    one.call("DELETE", f"/cards/{mine['id']}", 204)
    [(_, path, gone)] = friend.told()
    assert (path, gone["valid"]) == ("tokens/DE/ONE/04%2FA1?type=RFID", False)
    # It is the same one again for them.
    card(one, "04/A1")
    [(_, _, again)] = friend.told()
    assert (again["valid"], again["contract_id"]) == (True, gone["contract_id"])


def test_two_of_our_own_kind_understand_each_other(
    api: Api, owner: Engine, one: Network, two: Network, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What one says of its cards is what the other can read."""
    join(one, two)
    card(one)
    portal = api._client.portal
    assert portal
    portal.call(TokenReader(api._app.state.sessions, api._app.state.roaming).go_on)
    with owner.connect() as db:
        query = "SELECT uid, valid, whitelist FROM partner_tokens"
        assert [tuple(row) for row in db.execute(text(query))] == [
            ("04A1B2C3", True, "ALLOWED_OFFLINE")
        ]
