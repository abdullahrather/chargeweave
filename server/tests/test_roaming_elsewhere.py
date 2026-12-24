"""Partners tell us where our drivers can charge at theirs."""

import base64
from copy import deepcopy
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.fetching import Reader
from chargeweave.roaming.pushing import Pusher

from .conftest import Api
from .test_partners import Network, join
from .test_roaming_pull import PRICES, site, station

AT = "2027-01-02T00:00:00Z"
LATER = "2027-01-03T00:00:00Z"
CONNECTOR = {
    "id": "1",
    "standard": "IEC_62196_T2",
    "format": "SOCKET",
    "power_type": "AC_3_PHASE",
    "max_voltage": 230,
    "max_amperage": 32,
    "tariff_ids": ["T1"],
    "last_updated": AT,
}
EVSE = {
    "uid": "E1",
    "evse_id": "DE*TWO*E1",
    "status": "AVAILABLE",
    "capabilities": ["RFID_READER"],
    "connectors": [CONNECTOR],
    "last_updated": AT,
}
LOCATION: dict[str, Any] = {
    "country_code": "DE",
    "party_id": "TWO",
    "id": "Loc1",
    "publish": True,
    "address": "Lange Laube 7",
    "city": "Hannover",
    "country": "DEU",
    "coordinates": {"latitude": "52.380000", "longitude": "9.730000"},
    "time_zone": "Europe/Berlin",
    "evses": [EVSE],
    "last_updated": AT,
}
TARIFF: dict[str, Any] = {
    "country_code": "DE",
    "party_id": "TWO",
    "id": "T1",
    "currency": "EUR",
    "elements": [
        {
            "price_components": [{"type": "ENERGY", "price": 0.25, "vat": 19.0, "step_size": 1}],
            "restrictions": {"start_time": "08:00", "end_time": "20:00", "max_power": 32.0},
        }
    ],
    "last_updated": AT,
}
PLACE = "locations/DE/TWO/Loc1"


class Friend:
    """A partner that sends us something."""

    def __init__(self, api: Api, owner: Engine) -> None:
        self.api, self.owner = api, owner

    def answer(self, method: str, path: str, body: Any = None) -> Any:
        return self.api._client.request(
            method,
            f"/ocpi/2.2.1/{path if path == 'tokens' else f'yours/{path}'}",
            headers={"Authorization": f"Token {base64.b64encode(b'ours').decode()}"},
            json=body,
        )

    def look(self) -> None:
        """At our cards."""
        assert self.answer("GET", "tokens").status_code == 200

    def send(self, method: str, path: str, body: Any = None) -> tuple[int, int, Any]:
        answer = self.answer(method, path, body)
        said = answer.json()
        return answer.status_code, said["status_code"], said.get("data")


@pytest.fixture
def one(api: Api) -> Network:
    return Network(api, "mira@example.com", "ONE")


@pytest.fixture
def two(api: Api) -> Network:
    return Network(api, "jonas@example.com", "TWO")


@pytest.fixture
def friend(api: Api, owner: Engine, one: Network, two: Network) -> Friend:
    join(one, two)
    with owner.begin() as db:
        db.execute(text("UPDATE partners SET token_hash = sha256('ours') WHERE name = 'Two'"))
    return Friend(api, owner)


def test_a_partner_sends_a_location(friend: Friend) -> None:
    assert friend.send("GET", PLACE)[:2] == (404, 2003)
    assert friend.send("PUT", PLACE, LOCATION)[:2] == (200, 1000)
    # It doesn't matter how its id is written.
    assert friend.send("GET", "locations/de/two/LOC1")[2] == LOCATION
    assert friend.send("GET", f"{PLACE}/e1")[2] == EVSE
    assert friend.send("GET", f"{PLACE}/E1/1")[2] == CONNECTOR
    assert friend.send("GET", f"{PLACE}/E1/2")[:2] == (404, 2003)
    # One that was held up changes nothing.
    old = {**LOCATION, "city": "Celle", "last_updated": "2027-01-01T00:00:00Z"}
    assert friend.send("PUT", PLACE, old)[0] == 200
    assert friend.send("GET", PLACE)[2]["city"] == "Hannover"


def test_parts_of_a_location_change(friend: Friend) -> None:
    status = {"status": "CHARGING", "last_updated": LATER}
    assert friend.send("PATCH", f"{PLACE}/E1", status)[:2] == (404, 2003)
    assert friend.send("PUT", f"{PLACE}/E1", EVSE)[:2] == (404, 2003)
    friend.send("PUT", PLACE, LOCATION)
    assert friend.send("PATCH", f"{PLACE}/E1", status)[0] == 200
    now = friend.send("GET", PLACE)[2]
    assert (now["evses"][0]["status"], now["last_updated"]) == ("CHARGING", LATER)
    # An older one of the same charging point, and a new one next to it.
    assert friend.send("PUT", f"{PLACE}/E1", EVSE)[0] == 200
    assert friend.send("PUT", f"{PLACE}/E2", {**EVSE, "uid": "E2"})[0] == 200
    evses = friend.send("GET", PLACE)[2]["evses"]
    assert [(evse["uid"], evse["status"]) for evse in evses] == [
        ("E1", "CHARGING"),
        ("E2", "AVAILABLE"),
    ]

    price = {"tariff_ids": ["T2"], "last_updated": "2027-01-04T00:00:00Z"}
    assert friend.send("PATCH", f"{PLACE}/E2/1", price)[0] == 200
    evse = friend.send("GET", f"{PLACE}/E2")[2]
    assert evse["connectors"][0]["tariff_ids"] == ["T2"]
    assert evse["last_updated"] == price["last_updated"]
    assert friend.send("PUT", f"{PLACE}/E3/1", CONNECTOR)[:2] == (404, 2003)
    name = {"name": "Harbour", "last_updated": "2027-01-05T00:00:00Z"}
    friend.send("PATCH", PLACE, name)
    location = friend.send("GET", PLACE)[2]
    assert (location["name"], len(location["evses"])) == ("Harbour", 2)


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"id": "Other"}, 2001),
        ({"party_id": "ABC"}, 2001),
        ({"time_zone": "Europe/Atlantis"}, 2001),
        ({"time_zone": "../../etc/passwd"}, 2001),
        ({"city": "Han\0nover"}, 2001),
        ({"coordinates": {"latitude": "north", "longitude": "9.7"}}, 2001),
        ({"evses": [{**EVSE, "connectors": []}]}, 2001),
        ({"operator": {"name": "Two"}, "parking_type": "ON_MARS"}, 1000),
    ],
)
def test_a_location_is_checked(friend: Friend, change: dict[str, Any], code: int) -> None:
    assert friend.send("PUT", PLACE, {**LOCATION, **change})[1] == code


def test_wrong_changes_are_refused(friend: Friend) -> None:
    friend.send("PUT", PLACE, LOCATION)
    assert friend.send("PATCH", PLACE, {"name": "Harbour"})[:2] == (200, 2001)
    for path, change in ((PLACE, {"id": "x"}), (f"{PLACE}/E1", {"uid": "x"})):
        assert friend.send("PATCH", path, {**change, "last_updated": LATER})[:2] == (200, 2001)
    assert friend.send("PUT", f"{PLACE}/E1", [])[1] == 2001
    # It can't speak for somebody else.
    path = "locations/DE/ABC/Loc1"
    assert friend.send("PUT", path, {**LOCATION, "party_id": "ABC"})[:2] == (404, 2001)
    assert friend.send("GET", PLACE)[2] == LOCATION


def test_a_partner_sends_its_prices(friend: Friend) -> None:
    path = "tariffs/DE/TWO/T1"
    assert friend.send("PUT", path, TARIFF)[:2] == (200, 1000)
    kept = friend.send("GET", path)[2]
    assert kept["elements"][0]["price_components"] == TARIFF["elements"][0]["price_components"]
    assert kept["elements"][0]["restrictions"]["start_time"] == "08:00:00"
    wrong = deepcopy(TARIFF)
    wrong["elements"][0]["price_components"][0]["price"] = "free"
    assert friend.send("PUT", path, wrong)[1] == 2001
    assert friend.send("DELETE", path)[0] == 200
    assert friend.send("DELETE", path)[:2] == (404, 2003)
    assert friend.send("GET", path)[:2] == (404, 2003)


def test_one_partner_does_not_reach_the_things_of_another(
    api: Api, owner: Engine, one: Network, friend: Friend
) -> None:
    friend.send("PUT", PLACE, LOCATION)
    join(one, Network(api, "ada@example.com", "TRE"))
    with owner.begin() as db:
        db.execute(
            text(
                "UPDATE partners SET token_hash = NULL, their_token = NULL, state = 'ended'"
                " WHERE token_hash = sha256('ours')"
            )
        )
        db.execute(
            text(
                "UPDATE partners SET token_hash = sha256('ours') WHERE name = 'Two'"
                " AND state = 'connected'"
            )
        )
    assert friend.send("GET", PLACE)[:2] == (404, 2003)
    assert friend.send("PATCH", PLACE, {"name": "x", "last_updated": LATER})[:2] == (404, 2003)


def known(owner: Engine) -> dict[str, list[Any]]:
    with owner.connect() as db:
        found = db.execute(
            text(
                "SELECT kind, body FROM partner_objects JOIN partners ON partners.id = partner_id"
                " WHERE name = 'One' ORDER BY partner_objects.id"
            )
        )
        things: dict[str, list[Any]] = {"location": [], "tariff": []}
        for kind, body in found:
            things[kind].append(body)
        return things


def test_two_of_our_own_kind_understand_each_other(
    api: Api, owner: Engine, one: Network, two: Network
) -> None:
    """What one says of its stations is what the other can read, fetched or told."""
    join(one, two)
    prices = one.call("POST", "/price-lists", 201, name="Usual", prices=PRICES)
    one.call("PUT", "/usual-price-list", 204, price_list_id=prices["id"])
    here = site(one)
    machine = station(one, owner, here)
    portal = api._client.portal
    assert portal
    rest = (api._app.state.sessions, api._app.state.roaming)
    portal.call(Reader(*rest).go_on)
    [location], tariffs = known(owner).values()
    assert (location["id"], location["city"]) == (here, "Hannover")
    assert [evse["status"] for evse in location["evses"]] == ["AVAILABLE"] * 2
    assert location["evses"][0]["connectors"][0]["tariff_ids"] == [one_["id"] for one_ in tariffs]

    portal.call(Pusher(*rest).go_on)
    with owner.begin() as db:
        db.execute(
            text("UPDATE connectors SET status = 'charging' WHERE station_id = :id AND evse = 2"),
            {"id": machine},
        )
    portal.call(Pusher(*rest).go_on)
    [location], _ = known(owner).values()
    assert sorted(evse["status"] for evse in location["evses"]) == ["AVAILABLE", "CHARGING"]
    # Not shared any more.
    one.call("PUT", f"/sites/{here}/roaming", 200, address=None)
    portal.call(Pusher(*rest).go_on)
    [location], tariffs = known(owner).values()
    assert ({evse["status"] for evse in location["evses"]}, tariffs) == ({"REMOVED"}, [])
    with owner.begin() as db:
        db.execute(text("UPDATE partners SET locations_at = now()"))
    portal.call(Reader(*rest).go_on)
    assert known(owner) == {"location": [], "tariff": []}
