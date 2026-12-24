"""Partners are told what changed at our charging points."""

from typing import Any

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import Engine, text

from chargeweave.roaming import pushing
from chargeweave.roaming.outside import PartnerError, Refused
from chargeweave.roaming.pushing import Pusher

from .conftest import Api
from .test_partners import Network, join
from .test_roaming_pull import PRICES, site, station


class Friend:
    """A partner's server that wants to be told."""

    def __init__(self, api: Api, owner: Engine) -> None:
        self.api, self.owner = api, owner
        self.heard: list[tuple[str, str, Any]] = []
        self.headers: dict[str, str] = {}
        self.known: set[str] = set()
        self.down = False
        self.pusher = Pusher(api._app.state.sessions, api._app.state.roaming)

    async def ask(self, method: str, url: str, token: str, body: Any, headers: Any) -> Any:
        assert token == "their-token"
        if self.down:
            raise PartnerError("can't be reached")
        self.headers = headers
        path = url.removeprefix("https://friend.example/")
        self.heard.append((method, path, body))
        parts = path.split("/")
        if parts[0] == "locations":
            if len(parts) > 4 and parts[3] not in self.known:
                raise Refused("I don't know that place")
            self.known.add(parts[3])

    def told(self) -> list[tuple[str, str, Any]]:
        """What it hears in the next turn."""
        self.heard = []
        portal = self.api._client.portal
        assert portal
        portal.call(self.pusher.go_on)
        return self.heard

    def change(self, statement: str, **values: Any) -> None:
        with self.owner.begin() as db:
            db.execute(text(statement), values)


@pytest.fixture
def one(api: Api) -> Network:
    return Network(api, "mira@example.com", "ONE")


@pytest.fixture
def friend(api: Api, owner: Engine, one: Network, monkeypatch: pytest.MonkeyPatch) -> Friend:
    join(one, Network(api, "jonas@example.com", "TWO"))
    roaming = api._app.state.roaming
    friend = Friend(api, owner)
    monkeypatch.setattr(roaming, "ask", friend.ask)
    friend.change(
        "UPDATE partners SET their_token = :token, endpoints = CAST(:endpoints AS jsonb)"
        " WHERE name = 'Two'",
        token=roaming.seal("their-token"),
        endpoints='[{"identifier": "locations", "role": "RECEIVER",'
        ' "url": "https://friend.example/locations/"},'
        ' {"identifier": "tariffs", "role": "RECEIVER", "url": "https://friend.example/tariffs"}]',
    )
    return friend


def test_a_partner_is_told_what_changes(one: Network, owner: Engine, friend: Friend) -> None:
    prices = one.call("POST", "/price-lists", 201, name="Usual", prices=PRICES)
    one.call("PUT", "/usual-price-list", 204, price_list_id=prices["id"])
    here = site(one)
    machine = station(one, owner, here)
    # The prices first, then the whole place.
    [tariff, place] = friend.told()
    assert (tariff[0], tariff[1].split("/")[:3]) == ("PUT", ["tariffs", "DE", "ONE"])
    assert place[:2] == ("PUT", f"locations/DE/ONE/{here}")
    assert [evse["status"] for evse in place[2]["evses"]] == ["AVAILABLE"] * 2
    assert friend.headers == {
        "OCPI-from-country-code": "DE",
        "OCPI-from-party-id": "ONE",
        "OCPI-to-country-code": "DE",
        "OCPI-to-party-id": "TWO",
    }
    assert friend.told() == []

    friend.change(
        "UPDATE connectors SET status = 'charging' WHERE station_id = :id AND evse = 2", id=machine
    )
    [(method, path, evse)] = friend.told()
    assert (method, path) == ("PUT", f"locations/DE/ONE/{here}/{evse['uid']}")
    assert (evse["status"], evse["connectors"][0]["id"]) == ("CHARGING", "1")

    one.call("PUT", f"/sites/{here}/roaming", 200, address=None)
    *_, last = friend.told()
    assert last[0] == "DELETE"
    assert last[1] == tariff[1]
    assert {e["status"] for _, _, body in friend.heard if body for e in body["evses"]} == {
        "REMOVED"
    }


def test_one_that_was_away_hears_what_is_so_now(
    one: Network, owner: Engine, friend: Friend, api: Api
) -> None:
    here = site(one)
    machine = station(one, owner, here)
    friend.told()
    friend.down = True
    change = "UPDATE connectors SET status = :status WHERE station_id = :id AND evse = 1"
    for status in ("preparing", "charging"):
        friend.change(change, id=machine, status=status)
        assert friend.told() == []
        friend.change("UPDATE partners SET push_at = now()")
    with owner.connect() as db:
        query = "SELECT push_failures FROM partners WHERE name = 'Two'"
        assert db.scalar(text(query)) == 2
    assert not one.partners()[0]["reachable"]
    friend.down = False
    friend.change(change, id=machine, status="faulted")
    [(_, _, evse)] = friend.told()
    assert evse["status"] == "OUTOFORDER"
    with owner.connect() as db:
        assert db.scalar(text(query)) == 0
    assert one.partners()[0]["reachable"]


def test_after_a_failure_it_is_left_alone_for_a_while(one: Network, friend: Friend) -> None:
    site(one)
    friend.down = True
    friend.told()
    friend.down = False
    assert friend.told() == []
    friend.change("UPDATE partners SET push_at = push_at - interval '31 seconds'")
    assert len(friend.told()) == 1


def test_a_place_it_does_not_know_is_sent_whole(
    one: Network, owner: Engine, friend: Friend
) -> None:
    here = site(one)
    machine = station(one, owner, here)
    friend.told()
    friend.known.clear()
    friend.change("UPDATE connectors SET status = 'charging' WHERE station_id = :id", id=machine)
    refused, whole = friend.told()
    assert refused[1].startswith(f"{whole[1]}/")
    # And then nothing about its second charging point, which is in there.
    assert [evse["status"] for evse in whole[2]["evses"]] == ["CHARGING"] * 2
    assert friend.told() == []


def test_what_it_refuses_does_not_hold_up_the_rest(
    one: Network, friend: Friend, monkeypatch: pytest.MonkeyPatch
) -> None:
    site(one, "One")
    second = site(one, "Two")
    ask = friend.ask

    async def picky(method: str, url: str, token: str, body: Any, headers: Any) -> Any:
        if body["name"] == "One":
            raise Refused("no")
        await ask(method, url, token, body, headers)

    monkeypatch.setattr(friend.pusher._roaming, "ask", picky)
    assert [body["id"] for _, _, body in friend.told()] == [second]
    assert friend.told() == []


def test_many_changes_take_several_turns(
    one: Network, friend: Friend, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pushing, "MOST", 2)
    for number in range(5):
        site(one, str(number))
    turns = [[body["name"] for _, _, body in friend.told()] for _ in range(4)]
    assert [len(turn) for turn in turns] == [2, 2, 1, 0]
    assert sorted(name for turn in turns for name in turn) == ["0", "1", "2", "3", "4"]


def test_who_wants_nothing_or_is_no_partner_any_more_is_not_told(
    one: Network, friend: Friend
) -> None:
    friend.change("UPDATE partners SET endpoints = '[]' WHERE name = 'Two'")
    site(one)
    assert friend.told() == []
    friend.change(
        "UPDATE partners SET state = 'ended', token_hash = NULL, their_token = NULL,"
        ' endpoints = \'[{"identifier": "locations", "role": "RECEIVER", "url": "x"}]\''
        " WHERE name = 'Two'"
    )
    assert friend.told() == []


def test_a_lost_key_is_said_and_not_a_crash(
    one: Network, friend: Friend, caplog: pytest.LogCaptureFixture
) -> None:
    site(one)
    friend.change(
        "UPDATE partners SET their_token = :token WHERE name = 'Two'",
        token=Fernet(Fernet.generate_key()).encrypt(b"x"),
    )
    assert friend.told() == []
    assert "SECRETS_KEY" in caplog.text
