"""What the organisation sees of its partners' stations, and of the bills."""

from copy import deepcopy
from typing import Any

import pytest
from sqlalchemy import Engine, text

from .test_partners import Network
from .test_roaming_elsewhere import (
    CONNECTOR,
    EVSE,
    LATER,
    LOCATION,
    TARIFF,
    Friend,
    friend,
    one,
    two,
)
from .test_roaming_own_cards import card
from .test_roaming_their_bills import BACK, BILL, ENDED, SESSION

__all__ = ["friend", "one", "two"]

PLACE = "locations/DE/TWO"


def put(friend: Friend, path: str, body: Any) -> None:
    assert friend.send("PUT", f"{path}/{body['id']}", body)[:2] == (200, 1000)


def sites(network: Network, query: str = "") -> list[tuple[str, int, int]]:
    found = network.call("GET", f"/partner-sites{query}", 200)
    return [(site["id"], site["points"], site["free"]) for site in found]


def details(network: Network, want: int = 200, *, id: str = "loc1") -> Any:
    [partner] = network.partners()
    query = f"country_code=de&party_id=two&id={id}"
    return network.call("GET", f"/partners/{partner['id']}/site?{query}", want)


def test_where_partners_have_stations(one: Network, two: Network, friend: Friend) -> None:
    points = [
        EVSE,
        {**EVSE, "uid": "E2", "status": "CHARGING"},
        {**EVSE, "uid": "E3", "status": "REMOVED"},
    ]
    put(friend, PLACE, {**LOCATION, "evses": points})
    put(friend, PLACE, {**LOCATION, "id": "Loc2", "city": "Celle", "name": "100%", "evses": []})
    put(friend, PLACE, {**LOCATION, "id": "Loc3", "publish": False})
    assert sites(one) == [("Loc2", 0, 0), ("Loc1", 2, 1)]
    assert sites(one, "?limit=1&offset=1") == [("Loc1", 2, 1)]
    # Each word has to be somewhere, also in the partner's name.
    assert sites(one, "?search=hannover%20LANGE%20two") == [("Loc1", 2, 1)]
    assert sites(one, "?search=100%25") == [("Loc2", 0, 0)]
    assert sites(one, "?search=hannover%20celle") == []
    assert sites(two) == []
    details(one, 404, id="Loc3")
    with friend.owner.begin() as db:
        db.execute(
            text("UPDATE partners SET state = 'ended', token_hash = NULL, their_token = NULL")
        )
    assert sites(one) == []
    details(one, 404)


def test_what_it_costs_there(one: Network, friend: Friend) -> None:
    fast = {
        **CONNECTOR,
        "id": "2",
        "standard": "IEC_62196_T2_COMBO",
        "power_type": "DC",
        "max_electric_power": 150_000,
        "tariff_ids": ["t1", "gone", "CASH", "OLD", "NEW"],
    }
    strange = {**CONNECTOR, "id": "3", "standard": "DOMESTIC_F", "power_type": "AC_1_PHASE"}
    strange |= {"max_amperage": 16, "tariff_ids": []}
    evses = [
        {**EVSE, "connectors": [CONNECTOR, fast, strange]},
        {**EVSE, "uid": "E2", "status": "INOPERATIVE", "evse_id": None},
        {**EVSE, "uid": "E3", "status": "HOVERING"},
        {**EVSE, "uid": "E4", "status": "REMOVED"},
    ]
    put(friend, PLACE, {**LOCATION, "evses": evses})
    tariff = deepcopy(TARIFF)
    tariff["elements"].append(
        {"price_components": [{"type": "PARKING_TIME", "price": 3.0, "step_size": 60}]}
    )
    tariff["tariff_alt_text"] = [{"language": "en", "text": "Cheap"}]
    tariff["max_price"] = {"excl_vat": 40.0}
    put(friend, "tariffs/DE/TWO", tariff)
    put(friend, "tariffs/DE/TWO", {**TARIFF, "id": "CASH", "type": "AD_HOC_PAYMENT"})
    put(friend, "tariffs/DE/TWO", {**TARIFF, "id": "OLD", "end_date_time": "2020-01-01T00:00:00Z"})
    put(friend, "tariffs/DE/TWO", {**TARIFF, "id": "UNUSED"})

    found = details(one)
    assert (found["latitude"], found["longitude"], found["free"]) == (52.38, 9.73, 1)
    states = [(point["uid"], point["state"]) for point in found["charging_points"]]
    assert states == [("E1", "free"), ("E2", "out_of_order"), ("E3", "unknown")]
    connectors = found["charging_points"][0]["connectors"]
    assert [(one["plug"], float(one["kilowatts"]), one["tariff_ids"]) for one in connectors] == [
        ("type_2", 22.08, ["T1"]),
        ("ccs", 150, ["T1"]),
        ("DOMESTIC_F", 3.68, []),
    ]
    [prices] = found["tariffs"]
    assert (prices["id"], prices["texts"], prices["least_net"]) == ("T1", {"en": "Cheap"}, None)
    assert float(prices["most_net"]) == 40
    energy, parking = prices["prices"]
    assert (energy["kind"], float(energy["net"]), float(energy["gross"])) == (
        "energy",
        0.25,
        0.2975,
    )
    assert energy["limits"]["start_time"] == "08:00:00"
    assert (parking["kind"], parking["gross"], parking["limits"]) == ("parking_time", None, None)


def test_sessions_that_there_is_no_bill_for(one: Network, two: Network, friend: Friend) -> None:
    mine = card(one)
    put(friend, PLACE, LOCATION)
    path = "sessions/DE/TWO"
    over = {"status": "COMPLETED", "end_date_time": ENDED, "last_updated": LATER}
    put(friend, path, {**SESSION, **over, "id": "S0", "start_date_time": "2027-01-06T09:00:00Z"})
    put(friend, path, {**SESSION, "location_id": "?", "total_cost": {"excl_vat": 2.5}})
    put(friend, path, {**SESSION, "id": "S2", "status": "INVALID"})
    first, second = one.call("GET", "/partner-sessions", 200)
    assert (first["id"], first["goes_on"], first["place"]) == ("S1", True, None)
    assert (float(first["kwh"]), float(first["net"]), first["currency"]) == (5.5, 2.5, "EUR")
    assert first["card"] == {"id": mine["id"], "label": "Van 7"}
    assert (second["id"], second["goes_on"], second["net"]) == ("S0", False, None)
    assert (second["place"]["address"], second["partner"]) == ("Lange Laube 7", "Two")
    assert two.call("GET", "/partner-sessions", 200) == []

    assert friend.send("POST", "cdrs", BILL)[1] == 1000
    assert [one["id"] for one in one.call("GET", "/partner-sessions", 200)] == ["S0"]


def bills(network: Network, query: str = "") -> list[tuple[str, list[str], bool]]:
    found = network.call("GET", f"/partner-bills{query}", 200)
    return [(bill["number"], bill["problems"], bill["taken_back"]) for bill in found]


@pytest.fixture
def billed(one: Network, friend: Friend) -> Friend:
    card(one)
    friend.look()
    return friend


def test_a_bill_as_people_see_it(one: Network, two: Network, billed: Friend) -> None:
    assert billed.send("POST", "cdrs", BILL)[1] == 1000
    [bill] = one.call("GET", "/partner-bills", 200)
    assert (bill["card"]["label"], bill["place"]["city"], bill["partner"]) == (
        "Van 7",
        "Hannover",
        "Two",
    )
    amounts = [float(bill[name]) for name in ("net", "gross", "expected_net", "kwh")]
    assert amounts == [10, 11.9, 10, 20]
    assert (bill["problems"], bill["takes_back"], bill["unchecked"]) == ([], None, None)
    assert two.call("GET", "/partner-bills", 200) == []


def test_a_session_that_is_billed_twice(one: Network, billed: Friend) -> None:
    def send(bill: Any, **more: Any) -> None:
        assert billed.send("POST", "cdrs", {**bill, **more})[1] == 1000

    send(BILL)
    send(BILL, id="B2", session_id="s1")
    send(BILL, id="B3", session_id="S3")
    # Without a session nobody can know.
    send({name: value for name, value in BILL.items() if name != "session_id"}, id="B4")
    assert bills(one) == [
        ("B4", [], False),
        ("B3", [], False),
        ("B2", ["twice"], False),
        ("B1", [], False),
    ]
    assert bills(one, "?wrong=true") == [("B2", ["twice"], False)]
    [last] = one.call("GET", "/partner-bills?limit=1", 200)
    assert [number for number, *_ in bills(one, f"?before={last['id']}")] == ["B3", "B2", "B1"]

    # The first one is taken back, so the second one is right.
    send(BACK)
    assert bills(one, "?wrong=true") == []
    assert bills(one)[0] == ("B1-C", [], False)
    assert bills(one)[-1] == ("B1", [], True)
    [back] = one.call("GET", "/partner-bills?limit=1", 200)
    assert (back["takes_back"], float(back["net"])) == ("B1", -10)


def test_a_bill_outlives_its_partner(one: Network, billed: Friend, owner: Engine) -> None:
    assert billed.send("POST", "cdrs", BILL)[1] == 1000
    with owner.begin() as db:
        db.execute(text("DELETE FROM partners WHERE name = 'Two'"))
        db.execute(text("DELETE FROM cards"))
    [bill] = one.call("GET", "/partner-bills", 200)
    assert (bill["partner"], bill["partner_id"], bill["card"]) == ("Two", None, None)
