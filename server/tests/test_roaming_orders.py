"""We have partners start and stop charging for our cards."""

import asyncio
from collections.abc import Mapping
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.fetching import Reader
from chargeweave.roaming.outside import NONE, PartnerError, Refused
from chargeweave.roaming.remote import Answerer

from .conftest import Api
from .test_gateway import BOOT_16, Charger, Setup, obey, setup
from .test_partners import Network, join
from .test_roaming_elsewhere import LOCATION, Friend, friend, one, two
from .test_roaming_own_cards import card, change
from .test_roaming_remote import start
from .test_roaming_their_bills import ENDED, SESSION

__all__ = ["friend", "one", "setup", "two"]


class Partner:
    """Takes our commands, and says to them what a test wants."""

    def __init__(self, network: Network, friend: Friend) -> None:
        self.network, self.friend = network, friend
        self.heard: list[tuple[str, Any]] = []
        self.first: Any = {"result": "ACCEPTED", "timeout": 30}
        [partner] = network.partners()
        self.card = card(network)["id"]
        self.whose = {"partner_id": partner["id"], "country_code": "de", "party_id": "two"}
        self.place = {"location_id": "LOC1", "evse_uid": "e1", "connector_id": "1"}
        assert friend.send("PUT", "locations/DE/TWO/Loc1", LOCATION)[0] == 200
        assert friend.send("PUT", "sessions/DE/TWO/S1", SESSION)[0] == 200

    async def ask(
        self, method: str, url: str, token: str, body: Any, headers: Mapping[str, str] = NONE
    ) -> Any:
        assert (method, headers["OCPI-to-party-id"]) == ("POST", "TWO")
        self.heard.append((url, body))
        if isinstance(self.first, Exception):
            raise self.first
        return self.first

    def start(self, want: int = 201, **more: Any) -> Any:
        body = {"kind": "start", **self.whose, **self.place, "card_id": self.card, **more}
        return self.network.call("POST", "/partner-commands", want, **body)

    def stop(self, want: int = 201, **more: Any) -> Any:
        body = {"kind": "stop", **self.whose, "session_id": "s1", **more}
        return self.network.call("POST", "/partner-commands", want, **body)

    def now(self, order: Any) -> tuple[str, str | None, str | None]:
        found = self.network.call("GET", f"/partner-commands/{order['id']}", 200)
        return found["status"], found["answer"], found["message"]


@pytest.fixture
def partner(one: Network, friend: Friend, monkeypatch: pytest.MonkeyPatch) -> Partner:
    partner = Partner(one, friend)
    monkeypatch.setattr(one.api._app.state.roaming, "ask", partner.ask)
    return partner


def test_a_start_and_what_the_station_said(partner: Partner) -> None:
    order = partner.start()
    assert (order["status"], order["answer"]) == ("waiting", "ACCEPTED")
    [(url, body)] = partner.heard
    assert url.endswith("/commands/START_SESSION")
    # As the partner writes them.
    assert (body["location_id"], body["evse_uid"], body["connector_id"]) == ("Loc1", "E1", "1")
    assert (body["token"]["uid"], body["token"]["party_id"]) == ("04A1B2C3", "ONE")
    path = f"commands/{order['id']}"
    assert body["response_url"].endswith(f"/2.3.0/yours/{path}")

    texts = [{"language": "de", "text": "Belegt"}, {"language": "en", "text": "Taken"}]
    second = {"result": "EVSE_OCCUPIED", "message": texts}
    assert partner.friend.send("POST", path, second)[:2] == (200, 1000)
    assert partner.now(order) == ("refused", "EVSE_OCCUPIED", "Taken")
    # What is sent again changes nothing.
    assert partner.friend.send("POST", path, {"result": "ACCEPTED"})[:2] == (200, 1000)
    assert partner.now(order) == ("refused", "EVSE_OCCUPIED", "Taken")
    assert partner.network.history()[0] == ("partner.start_asked", "Mira")


@pytest.mark.parametrize(
    ("first", "status", "answer"),
    [
        ({"result": "REJECTED", "timeout": 30}, "refused", "REJECTED"),
        ({"result": "ACCEPTED", "timeout": 0}, "unanswered", "ACCEPTED"),
        (Refused("refused with 404"), "refused", "REJECTED"),
        (PartnerError("can't be reached"), "unanswered", None),
        ({"timeout": 30}, "unanswered", None),
        (None, "unanswered", None),
    ],
)
def test_what_the_partner_says_at_once(
    partner: Partner, first: Any, status: str, answer: str | None
) -> None:
    partner.first = first
    order = partner.stop()
    assert partner.heard[0][1]["session_id"] == "S1"
    assert (order["status"], order["answer"]) == (status, answer)
    # It did arrive after all.
    assert partner.friend.send("POST", f"commands/{order['id']}", {"result": "ACCEPTED"})[0] == 200
    assert partner.now(order)[:2] == ("done", "ACCEPTED")


def test_the_station_can_be_quicker_than_the_partner(
    partner: Partner, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def ask(method: str, url: str, token: str, body: Any, headers: Any = NONE) -> Any:
        path = body["response_url"].split("/yours/")[1]
        said = {"result": "FAILED", "message": [{"language": "en", "text": "Broken"}]}
        assert (await asyncio.to_thread(partner.friend.send, "POST", path, said))[0] == 200
        return {"result": "ACCEPTED", "timeout": 30}

    monkeypatch.setattr(partner.network.api._app.state.roaming, "ask", ask)
    order = partner.start()
    assert (order["status"], order["answer"], order["message"]) == ("refused", "FAILED", "Broken")


def test_what_is_not_asked(partner: Partner, owner: Engine) -> None:
    for wrong in ("location_id", "evse_uid", "connector_id"):
        partner.start(404, **{wrong: "x"})
    partner.start(404, party_id="ABC")
    partner.start(404, card_id=str(uuid4()))
    partner.start(404, partner_id=str(uuid4()))
    partner.stop(404, session_id="x")
    [mine] = partner.network.call("GET", "/cards", 200)
    for forbidden in ({"at_partners": False}, {"blocked": True}):
        change(partner.network, mine, **forbidden)
        assert partner.start(409)["code"] == "card_not_allowed"
    over = {**SESSION, "status": "COMPLETED", "end_date_time": ENDED}
    partner.friend.send("PUT", "sessions/DE/TWO/S1", over)
    assert partner.stop(409)["code"] == "session_over"
    with owner.begin() as db:
        db.execute(text("UPDATE partners SET endpoints = '[]' WHERE name = 'Two'"))
    assert partner.start(409)["code"] == "no_commands"
    assert partner.heard == []


def test_somebody_elses_commands(partner: Partner, two: Network, owner: Engine) -> None:
    order = partner.start()
    path = f"commands/{order['id']}"
    two.call("GET", f"/partner-{path}", 404)
    said = {"result": "ACCEPTED"}
    assert partner.friend.send("POST", "commands/x", said)[:2] == (404, 2000)
    assert partner.friend.send("POST", path, {})[:2] == (200, 2001)
    with owner.begin() as db:
        # The same organisation, but another partner of it.
        db.execute(
            text(
                "WITH other AS (INSERT INTO partners (organisation_id, name, state)"
                " SELECT organisation_id, 'Three', 'ended' FROM partners WHERE name = 'Two'"
                " RETURNING id) UPDATE partner_orders SET partner_id = other.id FROM other"
            )
        )
    assert partner.friend.send("POST", path, said)[:2] == (404, 2000)
    assert partner.now(order)[0] == "waiting"


class Host(Network):
    """The organisation with a station that is really connected."""

    def __init__(self, setup: Setup) -> None:
        self.api, self.token, self.base, self.party = setup.api, setup.token, setup.base, "ONE"
        self.call("PUT", "/roaming", 200, country="DE", party="ONE")
        address = '{"street": "Quay 1", "postal_code": "24103", "city": "Kiel", "country": "DEU"}'
        with setup.owner.begin() as db:
            db.execute(
                text("UPDATE sites SET latitude = 54, longitude = 10, roaming_address = :a"),
                {"a": address},
            )
            db.execute(text("UPDATE stations SET plug = 'type_2', kilowatts = 22"))
            db.execute(
                text(
                    "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
                    " SELECT organisation_id, id, 2, 1, 'available' FROM stations"
                )
            )


def test_two_of_our_own_kind_understand_each_other(api: Api, setup: Setup, two: Network) -> None:
    """From the start to the stop, at a station that is connected to the other one."""
    join(Host(setup), two)
    number = card(two)["id"]
    [partner] = two.partners()
    whose = {"partner_id": partner["id"], "country_code": "DE", "party_id": "ONE"}
    sessions, roaming = api._app.state.sessions, api._app.state.roaming
    portal = api._client.portal
    assert portal

    def rows(query: str) -> list[Any]:
        with setup.owner.connect() as db:
            return list(db.execute(text(query)).scalars())

    def fetch() -> None:
        with setup.owner.begin() as db:
            db.execute(text("UPDATE partners SET sessions_at = now()"))
        portal.call(Reader(sessions, roaming).go_on)

    def tell(kind: str, **more: Any) -> Any:
        return two.call("POST", "/partner-commands", 201, kind=kind, **whose, **more)

    async def became(order: Any) -> str:
        for _ in range(200):
            await asyncio.to_thread(portal.call, Answerer(sessions, roaming).go_on)
            path = f"/partner-commands/{order['id']}"
            now = await asyncio.to_thread(two.call, "GET", path, 200)
            if now["status"] != "waiting":
                return str(now["status"])
            await asyncio.sleep(0.02)
        return "waiting"

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)
            await charger.call("BootNotification", BOOT_16)
            await asyncio.to_thread(fetch)
            [place] = rows("SELECT body FROM partner_objects WHERE kind = 'location'")
            where = {
                "location_id": place["id"],
                "evse_uid": place["evses"][0]["uid"],
                "connector_id": place["evses"][0]["connectors"][0]["id"],
            }
            order = await asyncio.to_thread(tell, "start", card_id=number, **where)
            assert order["status"] == "waiting"
            _, payload = await obey(charger, "Accepted")
            assert await became(order) == "done"
            await start(charger, "ocpp1.6", payload["idTag"])
            await asyncio.to_thread(fetch)
            [session] = rows("SELECT body FROM partner_objects WHERE kind = 'session'")
            assert session["cdr_token"]["uid"] == "04A1B2C3"
            order = await asyncio.to_thread(tell, "stop", session_id=session["id"])
            await obey(charger, "Rejected")
            assert await became(order) == "refused"

    setup.run(scenario)
