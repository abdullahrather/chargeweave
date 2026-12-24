"""A partner fetches our locations and tariffs over OCPI."""

import base64
from typing import Any

import pytest
from sqlalchemy import Engine, text

from .conftest import Api
from .test_partners import Network, join

PRICES = {"currency": "EUR", "tax_percent": 19, "parts": [{"kind": "energy", "price": 0.49}]}
ADDRESS = {"street": "Lange Laube 7", "postal_code": "30159", "city": "Hannover", "country": "DEU"}


class Reader:
    """The partner's server, with the token it got."""

    def __init__(self, api: Api, owner: Engine, one: Network, two: Network) -> None:
        self.api, self.token = api, "the-partners-token"
        join(one, two)
        with owner.begin() as db:
            # Ours only keeps the hash of the real one.
            db.execute(
                text(
                    "UPDATE partners SET token_hash = sha256(CAST(:token AS bytea))"
                    " WHERE name = 'Two'"
                ),
                {"token": self.token.encode()},
            )

    def _ask(self, path: str) -> Any:
        shown = base64.b64encode(self.token.encode()).decode()
        headers = {"Authorization": f"Token {shown}"}
        return self.api._client.get(f"/ocpi/2.2.1{path}", headers=headers)

    def ask(self, path: str, want: int = 200) -> tuple[Any, Any]:
        answer = self._ask(path)
        assert answer.status_code == want, answer.text
        return answer.json().get("data"), answer.headers

    def refused(self, path: str) -> int:
        """OCPI wants no HTTP error for what it understood."""
        answer = self._ask(path)
        assert answer.status_code == 200, answer.text
        return int(answer.json()["status_code"])

    def get(self, path: str) -> Any:
        return self.ask(path)[0]


@pytest.fixture
def one(api: Api) -> Network:
    return Network(api, "mira@example.com", "ONE")


@pytest.fixture
def two(api: Api) -> Network:
    return Network(api, "jonas@example.com", "TWO")


@pytest.fixture
def reader(api: Api, owner: Engine, one: Network, two: Network) -> Reader:
    return Reader(api, owner, one, two)


def site(network: Network, name: str = "Harbour", *, shared: bool = True) -> str:
    position = {"latitude": 52.38, "longitude": 9.73}
    made = network.call("POST", "/sites", 201, name=name, address="x", position=position)
    if shared:
        network.call("PUT", f"/sites/{made['id']}/roaming", 200, address=ADDRESS)
    return str(made["id"])


def station(network: Network, owner: Engine, site_id: str, name: str = "HA-1") -> str:
    """One that is online, with two charging points."""
    made = network.call("POST", f"/sites/{site_id}/stations", 201, name=name, identity=name)
    outlet = {"kilowatts": 22, "plug": "type_2"}
    network.call("PUT", f"/stations/{made['id']}/outlet", 200, outlet=outlet)
    with owner.begin() as db:
        db.execute(
            text(
                "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
                " SELECT organisation_id, id, evse, 1, 'available' FROM stations,"
                " generate_series(1, 2) AS evse WHERE id = :id"
            ),
            {"id": made["id"]},
        )
        db.execute(
            text(
                "UPDATE stations SET connection_id = uuidv7(), last_seen_at = now() WHERE id = :id"
            ),
            {"id": made["id"]},
        )
    return str(made["id"])


def test_a_partner_sees_what_is_shared(one: Network, owner: Engine, reader: Reader) -> None:
    prices = one.call("POST", "/price-lists", 201, name="Usual", prices=PRICES)
    one.call("PUT", "/usual-price-list", 204, price_list_id=prices["id"])
    shared = site(one)
    station(one, owner, shared)
    station(one, owner, site(one, "Depot", shared=False), "DE-1")

    [location] = reader.get("/locations")
    assert (location["country_code"], location["party_id"]) == ("DE", "ONE")
    assert (location["id"], location["name"], location["city"]) == (shared, "Harbour", "Hannover")
    assert location["coordinates"] == {"latitude": "52.380000", "longitude": "9.730000"}
    assert location["time_zone"] == "Europe/Berlin"
    first, second = location["evses"]
    assert {first["status"], second["status"]} == {"AVAILABLE"}
    assert first["evse_id"].startswith("DE*ONE*E")
    assert first["physical_reference"] == "HA-1"
    [tariff] = reader.get("/tariffs")
    [connector] = first["connectors"]
    assert connector["tariff_ids"] == [tariff["id"]]
    assert tariff["elements"][0]["price_components"][0]["price"] == 0.4118

    path = f"/locations/{shared}"
    assert reader.get(path) == location
    assert reader.get(f"{path}/{first['uid']}") == first
    assert reader.get(f"{path}/{first['uid']}/1") == connector
    for unknown in ("/locations/x", f"/locations/{first['uid']}", f"{path}/x", f"{path}/x/1"):
        reader.ask(unknown, 404)


def test_only_what_changed_has_a_new_time(one: Network, owner: Engine, reader: Reader) -> None:
    here = station(one, owner, site(one))
    site(one, "Station square")
    before = reader.get("/locations")
    assert reader.get("/locations") == before
    with owner.begin() as db:
        db.execute(
            text("UPDATE connectors SET status = 'charging' WHERE station_id = :id AND evse = 2"),
            {"id": here},
        )
    latest = max(location["last_updated"] for location in before)
    changed = reader.get(f"/locations?date_from={latest}")
    [location] = [one for one in changed if one["name"] == "Harbour"]
    assert [evse["status"] for evse in location["evses"]] == ["AVAILABLE", "CHARGING"]
    assert location["last_updated"] == location["evses"][1]["last_updated"] > latest
    assert location["evses"][0] == before[0]["evses"][0]
    # Its end isn't included.
    earliest = min(location["last_updated"] for location in before)
    assert reader.get(f"/locations?date_to={earliest}") == []


def test_what_is_gone_is_said_to_those_who_ask_for_changes(
    one: Network, owner: Engine, reader: Reader
) -> None:
    here = site(one)
    first = station(one, owner, here)
    station(one, owner, here, "HA-2")
    [before] = reader.get("/locations")
    since = f"/locations?date_from={before['last_updated']}"
    one.call("DELETE", f"/stations/{first}", 204)
    assert len(reader.get("/locations")[0]["evses"]) == 2
    evses = reader.get(since)[0]["evses"]
    assert [evse["status"] for evse in evses] == ["REMOVED"] * 2 + ["AVAILABLE"] * 2
    assert ["evse_id" in evse for evse in evses] == [False] * 2 + [True] * 2

    one.call("PUT", f"/sites/{here}/roaming", 200, address=None)
    assert reader.get("/locations") == []
    assert {evse["status"] for evse in reader.get(since)[0]["evses"]} == {"REMOVED"}

    one.call("PUT", f"/sites/{here}/roaming", 200, address=ADDRESS)
    [again] = reader.get("/locations")
    assert [evse["uid"] for evse in again["evses"]] == [evse["uid"] for evse in evses[2:]]


def test_page_by_page(one: Network, reader: Reader) -> None:
    for number in range(3):
        site(one, f"Site {number}")
    found, headers = reader.ask("/locations?limit=2")
    assert [location["name"] for location in found] == ["Site 0", "Site 1"]
    assert (headers["X-Total-Count"], headers["X-Limit"]) == ("3", "100")
    url, rel = headers["Link"].split("; ")
    assert rel == 'rel="next"'
    path = url.strip("<>").removeprefix("http://partners.test/ocpi/2.2.1")
    found, headers = reader.ask(path)
    assert [location["name"] for location in found] == ["Site 2"]
    assert "Link" not in headers
    for wrong in ("limit=0", "offset=-1", "offset=x", "date_from=yesterday", f"offset={2**70}"):
        assert reader.refused(f"/locations?{wrong}") == 2001


def test_new_prices_are_told_in_advance(one: Network, owner: Engine, reader: Reader) -> None:
    prices = one.call("POST", "/price-lists", 201, name="Usual", prices=PRICES)
    here = site(one)
    station(one, owner, here)
    one.call("PUT", f"/sites/{here}/price-list", 204, price_list_id=prices["id"])
    [now] = reader.get("/tariffs")
    assert "end_date_time" not in now
    later = "2099-01-01T00:00:00Z"
    one.call("POST", f"/price-lists/{prices['id']}/versions", 201, prices=PRICES, valid_from=later)
    now, then = reader.get("/tariffs")
    assert now["end_date_time"] == then["start_date_time"] == "2099-01-01T00:00:00.000Z"
    connector = reader.get("/locations")[0]["evses"][0]["connectors"][0]
    assert connector["tariff_ids"] == [now["id"], then["id"]]


def test_only_registered_partners_may_look(api: Api, one: Network, reader: Reader) -> None:
    site(one)
    _, reader.token = one.invite()
    reader.ask("/locations", 401)
    reader.ask("/tariffs", 401)
    reader.ask("/sessions", 401)
    reader.ask("/cdrs", 401)
    # But they learn where it will be.
    assert {one["identifier"] for one in reader.get("")["endpoints"]} == {
        "credentials",
        "locations",
        "tariffs",
        "sessions",
        "cdrs",
        "commands",
        "tokens",
    }


def test_a_partner_of_one_does_not_see_the_other(
    two: Network, owner: Engine, reader: Reader
) -> None:
    station(two, owner, site(two))
    assert reader.get("/locations") == []


def test_sharing_a_site(one: Network) -> None:
    made = one.call("POST", "/sites", 201, name="Harbour", address="x")
    path = f"/sites/{made['id']}/roaming"
    assert made["roaming"] is None
    assert one.call("PUT", path, 409, address=ADDRESS)["code"] == "no_position"
    one.call("PUT", path, 422, address={**ADDRESS, "country": "USA"})
    here = site(one, "Square")
    assert one.call("GET", f"/sites/{here}", 200)["roaming"] == ADDRESS
    one.call("PUT", f"/sites/{here}/roaming", 200, address=None)
    log = one.call("GET", "/audit-log", 200)
    assert [entry["action"] for entry in log][:2] == ["site.unshared", "site.shared"]


def test_an_answer_says_which_question_it_is_for(api: Api, reader: Reader) -> None:
    shown = base64.b64encode(reader.token.encode()).decode()
    asked = {
        "X-Request-ID": "r",
        "X-Correlation-ID": "c",
        "OCPI-from-country-code": "DE",
        "OCPI-from-party-id": "TWO",
        "OCPI-to-country-code": "DE",
        "OCPI-to-party-id": "ONE",
    }
    for token, status in ((shown, 200), ("wrong", 401)):
        headers = {**asked, "Authorization": f"Token {token}"}
        answer = api._client.get("/ocpi/2.2.1/locations", headers=headers)
        assert answer.status_code == status
        assert (answer.headers["X-Request-ID"], answer.headers["X-Correlation-ID"]) == ("r", "c")
        assert answer.headers["OCPI-from-party-id"] == "ONE"
        assert answer.headers["OCPI-to-party-id"] == "TWO"
