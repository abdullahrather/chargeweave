"""The cards and apps of partners' drivers."""

import base64
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.fetching import Reader
from chargeweave.roaming.outside import PartnerError

from .conftest import Api
from .test_partners import Network, join

TOKEN = {
    "country_code": "DE",
    "party_id": "TWO",
    "uid": "04a1b2c3",
    "type": "RFID",
    "contract_id": "DE-TWO-C00000001-X",
    "issuer": "Two",
    "valid": True,
    "whitelist": "ALLOWED",
    "last_updated": "2027-01-02T00:00:00Z",
}


class Friend:
    def __init__(self, api: Api, owner: Engine) -> None:
        self.api, self.owner = api, owner
        self.reader = Reader(api._app.state.sessions, api._app.state.roaming)
        self.has: list[Any] = []
        self.asked: list[str] = []
        self.down = False

    def send(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        shown = base64.b64encode(b"ours").decode()
        answer = self.api._client.request(
            method,
            f"/ocpi/2.2.1/tokens/{path}",
            headers={"Authorization": f"Token {shown}"},
            json=body,
        )
        return answer.status_code, answer.json()

    async def ask(self, method: str, url: str, token: str, body: Any, headers: Any) -> Any:
        assert (method, token, body) == ("GET", "theirs", None)
        self.asked.append(url)
        if self.down:
            raise PartnerError("can't be reached")
        asked = parse_qs(urlsplit(url).query)
        offset = int(asked["offset"][0])
        # It gives less at once than it is asked for.
        return self.has[offset : offset + 2]

    def fetch(self) -> None:
        portal = self.api._client.portal
        assert portal
        portal.call(self.reader.go_on)

    def known(self) -> list[tuple[str, bool]]:
        with self.owner.connect() as db:
            found = db.execute(text("SELECT uid, valid FROM partner_tokens ORDER BY uid"))
            return [(uid, valid) for uid, valid in found]

    def due(self) -> None:
        with self.owner.begin() as db:
            db.execute(text("UPDATE partners SET tokens_at = now()"))


@pytest.fixture
def friend(api: Api, owner: Engine, monkeypatch: pytest.MonkeyPatch) -> Friend:
    join(Network(api, "mira@example.com", "ONE"), Network(api, "jonas@example.com", "TWO"))
    friend = Friend(api, owner)
    roaming = api._app.state.roaming
    monkeypatch.setattr(roaming, "ask", friend.ask)
    with owner.begin() as db:
        db.execute(
            text(
                "UPDATE partners SET token_hash = sha256('ours'), their_token = :theirs,"
                ' endpoints = \'[{"identifier": "tokens", "role": "SENDER",'
                ' "url": "https://friend.example/tokens"}]\''
                " WHERE name = 'Two'"
            ),
            {"theirs": roaming.seal("theirs")},
        )
    return friend


def test_a_partner_sends_a_token(friend: Friend) -> None:
    path = "de/two/04A1B2C3"
    assert friend.send("GET", path)[0] == 404
    assert friend.send("PATCH", path, {"valid": False, "last_updated": "2027-01-03T00:00:00Z"})[
        0
    ] == (404)
    assert friend.send("PUT", path, TOKEN)[1]["status_code"] == 1000
    assert friend.send("GET", path)[1]["data"] == {**TOKEN, "uid": "04A1B2C3"}
    assert friend.send("GET", f"{path}?type=APP_USER")[0] == 404

    status, _ = friend.send("PATCH", path, {"valid": False, "last_updated": "2027-01-03T00:00:00Z"})
    assert (status, friend.known()) == (200, [("04A1B2C3", False)])
    # An older message that was held up changes nothing.
    assert friend.send("PUT", path, TOKEN)[0] == 200
    assert friend.known() == [("04A1B2C3", False)]


def test_what_it_sends_is_checked(friend: Friend) -> None:
    path = "DE/TWO/04A1B2C3"
    wrong: list[Any] = [{}, [], {**TOKEN, "whitelist": "SOMETIMES"}]
    for body in wrong:
        assert friend.send("PUT", path, body)[1]["status_code"] == 2001
    assert friend.send("PUT", "DE/TWO/OTHER", TOKEN)[1]["status_code"] == 2001
    # It can't speak for somebody else.
    assert friend.send("PUT", "DE/ABC/04A1B2C3", {**TOKEN, "party_id": "ABC"})[0] == 404
    assert friend.known() == []
    friend.send("PUT", path, TOKEN)
    assert friend.send("PATCH", path, {"valid": False})[1]["status_code"] == 2001
    later = {"last_updated": "2027-02-01T00:00:00Z"}
    assert friend.send("PATCH", path, {**later, "uid": "OTHER"})[1]["status_code"] == 2001
    assert friend.send("PATCH", path, {**later, "valid": "maybe"})[1]["status_code"] == 2001
    assert friend.known() == [("04A1B2C3", True)]


def test_all_tokens_are_fetched_page_by_page(friend: Friend) -> None:
    friend.has = [{**TOKEN, "uid": str(number)} for number in range(5)]
    friend.has[1]["party_id"] = "ABC"  # not one of its own
    friend.has[2].pop("issuer")
    friend.fetch()
    assert friend.known() == [("0", True), ("3", True), ("4", True)]
    offsets = [parse_qs(urlsplit(url).query)["offset"][0] for url in friend.asked]
    assert offsets == ["0", "2", "4", "5"]
    friend.asked = []
    friend.fetch()
    assert friend.asked == []

    # What isn't in the list any more isn't good any more.
    friend.has = friend.has[3:]
    friend.due()
    friend.fetch()
    assert friend.known() == [("3", True), ("4", True)]


def test_a_list_that_stops_half_way_takes_nothing_away(friend: Friend) -> None:
    friend.has = [TOKEN]
    friend.fetch()
    friend.down = True
    friend.has = []
    friend.due()
    friend.fetch()
    assert friend.known() == [("04A1B2C3", True)]


def test_a_partner_that_knows_no_pages(
    friend: Friend, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def always(*_: Any) -> Any:
        return [TOKEN]

    monkeypatch.setattr(friend.reader._roaming, "ask", always)
    friend.fetch()
    assert "again and again" in caplog.text
    assert friend.known() == [("04A1B2C3", True)]
