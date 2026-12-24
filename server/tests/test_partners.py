"""Two organisations become roaming partners, over OCPI."""

import base64
from typing import Any

import pytest
from sqlalchemy import Engine, text

from .conftest import Api


class Network:
    """An organisation, and what partners can ask it."""

    def __init__(self, api: Api, email: str, party: str) -> None:
        self.api = api
        self.token = api.account(email)
        self.base = f"/organisations/{api.organisation(self.token, name=party)}"
        self.party = party
        self.call("PUT", "/roaming", 200, country="de", party=party.lower())

    def call(self, method: str, path: str, want: int, **body: Any) -> Any:
        status, answer = self.api.call(method, self.base + path, body or None, self.token)
        assert status == want, answer
        return answer

    def invite(self, name: str = "Friend") -> tuple[str, str]:
        invited = self.call("POST", "/partners", 201, name=name)
        assert invited["partner"]["state"] == "invited"
        return invited["url"], invited["token"]

    def partners(self) -> list[Any]:
        found: list[Any] = self.call("GET", "/partners", 200)
        return found

    def history(self) -> list[tuple[str, str | None]]:
        log = self.call("GET", "/audit-log", 200)
        return [(entry["action"], entry["actor"]) for entry in log if "partner." in entry["action"]]


@pytest.fixture
def one(api: Api) -> Network:
    return Network(api, "mira@example.com", "ONE")


@pytest.fixture
def two(api: Api) -> Network:
    return Network(api, "jonas@example.com", "TWO")


def ocpi(
    api: Api, method: str, path: str, token: str, body: Any = None, *, plain: bool = False
) -> Any:
    shown = token if plain else base64.b64encode(token.encode()).decode()
    headers = {"Authorization": f"Token {shown}"}
    answer = api._client.request(method, f"/ocpi{path}", headers=headers, json=body)
    return answer.status_code, answer.json()


def join(one: Network, two: Network) -> Any:
    url, token = one.invite("Two")
    return two.call("POST", "/partners/join", 201, name="One", url=url, token=token)


def test_two_networks_become_partners(one: Network, two: Network, owner: Engine) -> None:
    joined = join(one, two)
    assert (joined["state"], joined["version"]) == ("connected", "2.3.0")
    assert {(r["role"], r["country_code"], r["party_id"], r["name"]) for r in joined["roles"]} == {
        ("CPO", "DE", "ONE", "ONE"),
        ("EMSP", "DE", "ONE", "ONE"),
    }
    [partner] = one.partners()
    assert (partner["name"], partner["state"]) == ("Two", "connected")
    assert {role["party_id"] for role in partner["roles"]} == {"TWO"}
    assert one.history() == [("partner.accepted", None), ("partner.invited", "Mira")]
    assert two.history() == [("partner.connected", "Mira")]
    # The tokens they gave each other aren't readable in the database.
    with owner.connect() as db:
        for sealed in db.scalars(text("SELECT their_token FROM partners")):
            assert sealed.startswith(b"gAAAA")


def test_the_token_of_an_invitation_is_good_once(api: Api, one: Network, two: Network) -> None:
    url, token = one.invite()
    assert ocpi(api, "GET", "/versions", token)[0] == 200
    two.call("POST", "/partners/join", 201, name="One", url=url, token=token)
    assert ocpi(api, "GET", "/versions", token)[0] == 401
    refused = two.call("POST", "/partners/join", 409, name="One", url=url, token=token)
    assert refused["code"] == "partner_unreachable"
    # The try that failed leaves nothing behind.
    assert len(two.partners()) == 1


def test_when_a_partnership_ends_both_know(one: Network, two: Network) -> None:
    joined = join(one, two)
    two.call("DELETE", f"/partners/{joined['id']}", 204)
    assert [partner["state"] for partner in one.partners() + two.partners()] == ["ended"] * 2
    assert one.history()[0] == ("partner.left", None)
    two.call("DELETE", f"/partners/{joined['id']}", 204)
    assert two.partners() == []
    two.call("DELETE", f"/partners/{joined['id']}", 404)


def test_new_credentials_replace_the_old_ones(api: Api, one: Network, two: Network) -> None:
    url, first = one.invite()
    url_two, back = two.invite()
    ours = {
        "token": back,
        "url": url_two,
        "roles": [
            {
                "role": "EMSP",
                "party_id": "abc",
                "country_code": "nl",
                "business_details": {"name": "Abc"},
            }
        ],
    }
    path = "/2.2.1/credentials"
    assert ocpi(api, "PUT", path, first, ours)[0] == 405
    assert ocpi(api, "DELETE", path, first)[0] == 405
    status, answer = ocpi(api, "POST", path, first, ours)
    assert (status, answer["status_code"]) == (200, 1000)
    second = answer["data"]["token"]
    assert answer["data"]["url"] == url
    assert one.partners()[0]["roles"] == [
        {"role": "EMSP", "country_code": "NL", "party_id": "ABC", "name": "Abc"}
    ]
    assert ocpi(api, "POST", path, second, ours)[0] == 405
    third = ocpi(api, "PUT", path, second, ours)[1]["data"]["token"]
    assert ocpi(api, "GET", path, second)[0] == 401
    # It gets the token that it knows, and may send it without Base64, as older systems do.
    assert ocpi(api, "GET", path, third, plain=True)[1]["data"]["token"] == third
    assert ocpi(api, "DELETE", path, third)[1]["status_code"] == 1000
    assert ocpi(api, "GET", path, third)[0] == 401


def test_what_a_partner_sends_is_checked(api: Api, one: Network) -> None:
    _, token = one.invite()
    path = "/2.2.1/credentials"
    role = {
        "role": "CPO",
        "party_id": "TWO",
        "country_code": "DE",
        "business_details": {"name": "x"},
    }
    good = {"token": "x", "url": "http://partners.test/ocpi/versions", "roles": [role]}
    cases: list[tuple[dict[str, Any], int]] = [
        ({}, 2001),
        (good | {"roles": []}, 2001),
        (good | {"token": "with space"}, 2001),
        (good | {"roles": [role | {"party_id": "LONG"}]}, 2001),
        # Its token doesn't open its own server.
        (good, 3001),
    ]
    for wrong, code in cases:
        status, answer = ocpi(api, "POST", path, token, wrong)
        assert (status, answer["status_code"]) == (200, code), wrong
    assert one.partners()[0]["state"] == "invited"
    for shown in ("", "Token", "Bearer x", "Token ???"):
        assert (
            api._client.get("/ocpi/versions", headers={"Authorization": shown}).status_code == 401
        )


def test_who_we_are_stays_while_there_are_partners(one: Network, two: Network) -> None:
    taken = two.call("PUT", "/roaming", 409, country="DE", party="ONE")
    assert taken["code"] == "party_taken"
    joined = join(one, two)
    refused = two.call("PUT", "/roaming", 409, country="DE", party="NEW")
    assert refused["code"] == "has_partners"
    two.call("DELETE", f"/partners/{joined['id']}", 204)
    two.call("PUT", "/roaming", 200, country="DE", party="NEW")
    assert two.call("GET", "/roaming", 200) == {
        "available": True,
        "party": {"country": "DE", "party": "NEW"},
    }


def test_who_we_are_is_from_a_country_that_there_is(one: Network) -> None:
    # Found by the software of others, which refused all that came from one that there isn't.
    refused = one.call("PUT", "/roaming", 422, country="UK", party="ONE")
    assert list(refused["fields"]) == ["country"]
    one.call("PUT", "/roaming", 200, country="gb", party="ONE")


def test_partners_need_to_know_who_we_are(api: Api) -> None:
    mira = api.account("mira@example.com")
    base = f"/organisations/{api.organisation(mira)}"
    status, answer = api.call("POST", f"{base}/partners", {"name": "x"}, mira)
    assert (status, answer["code"]) == (409, "no_party")
