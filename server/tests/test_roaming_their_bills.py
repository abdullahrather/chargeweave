"""Partners tell us what our drivers did at their stations, and send bills for it."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.roaming.fetching import Reader
from chargeweave.roaming.outside import PartnerError

from .conftest import Api
from .test_partners import Network
from .test_roaming_elsewhere import LATER, LOCATION, TARIFF, Friend, friend, one, two
from .test_roaming_own_cards import card

__all__ = ["friend", "one", "two"]

BEGAN, ENDED = "2027-01-05T09:00:00Z", "2027-01-05T10:00:00Z"
OURS = {"country_code": "DE", "party_id": "TWO", "last_updated": ENDED}
DRIVER = {
    "cdr_token": {
        "country_code": "DE",
        "party_id": "ONE",
        "uid": "04A1B2C3",
        "type": "RFID",
        "contract_id": "DE-ONE-1",
    },
    "auth_method": "AUTH_REQUEST",
    "currency": "EUR",
}
SESSION: dict[str, Any] = {
    **OURS,
    **DRIVER,
    "id": "S1",
    "start_date_time": BEGAN,
    "kwh": 5.5,
    "location_id": "Loc1",
    "evse_uid": "E1",
    "connector_id": "1",
    "charging_periods": [
        {"start_date_time": BEGAN, "dimensions": [{"type": "ENERGY", "volume": 5.5}]}
    ],
    "status": "ACTIVE",
}
PRICES: dict[str, Any] = {
    **TARIFF,
    "elements": [
        {"price_components": [{"type": "ENERGY", "price": 0.5, "vat": 19.0, "step_size": 1}]}
    ],
}
BILL: dict[str, Any] = {
    **OURS,
    **DRIVER,
    "id": "B1",
    "session_id": "S1",
    "start_date_time": BEGAN,
    "end_date_time": ENDED,
    "cdr_location": {
        "id": "Loc1",
        "address": "Lange Laube 7",
        "city": "Hannover",
        "country": "DEU",
        "coordinates": {"latitude": "52.380000", "longitude": "9.730000"},
        "evse_uid": "E1",
        "evse_id": "DE*TWO*E1",
        "connector_id": "1",
        "connector_standard": "IEC_62196_T2",
        "connector_format": "SOCKET",
        "connector_power_type": "AC_3_PHASE",
    },
    "tariffs": [PRICES],
    "charging_periods": [
        {"start_date_time": BEGAN, "dimensions": [{"type": "ENERGY", "volume": 20.0}]}
    ],
    "total_cost": {"excl_vat": 10.0, "incl_vat": 11.9},
    "total_energy": 20.0,
    "total_time": 1.0,
}
BACK = {**BILL, "id": "B1-C", "credit": True, "credit_reference_id": "B1"}
BACK["total_cost"] = {"excl_vat": -10.0, "incl_vat": -11.9}


def bills(owner: Engine) -> list[Any]:
    with owner.connect() as db:
        return list(
            db.execute(
                text(
                    "SELECT number, problems, expected_net, unchecked, net, credits, partner,"
                    " card_id, vehicle_id FROM partner_bills ORDER BY id"
                )
            )
        )


def test_a_session_is_followed(friend: Friend) -> None:
    path = "sessions/DE/TWO/S1"
    assert friend.send("PATCH", path, {"kwh": 6, "last_updated": LATER})[:2] == (404, 2003)
    assert friend.send("PUT", path, SESSION)[:2] == (200, 1000)
    period = {
        "start_date_time": "2027-01-05T09:30:00Z",
        "dimensions": [{"type": "ENERGY", "volume": 0.5}],
    }
    change = {"kwh": 6, "charging_periods": [period], "last_updated": "2027-01-05T10:30:00Z"}
    for _ in range(2):  # once more, because the answer got lost
        assert friend.send("PATCH", path, change)[0] == 200
    now = friend.send("GET", path)[2]
    assert (now["kwh"], now["charging_periods"]) == (6, [*SESSION["charging_periods"], period])
    assert friend.send("PUT", path, SESSION)[0] == 200  # held up
    assert friend.send("PATCH", path, {"kwh": 1, "last_updated": BEGAN})[0] == 200
    assert friend.send("GET", path)[2] == now
    wrong = {"id": "S2", "last_updated": "2027-01-06T00:00:00Z"}
    assert friend.send("PATCH", path, wrong)[:2] == (200, 2001)
    assert friend.send("PATCH", path, {"kwh": 7})[:2] == (200, 2001)


def test_a_bill_that_is_right(one: Network, friend: Friend, owner: Engine) -> None:
    van = one.call("POST", "/vehicles", 201, name="Van 7")
    mine = card(one, vehicle_id=van["id"])
    friend.send("PUT", "tariffs/DE/TWO/T1", PRICES)
    # Partners fetch it, or are told of it, before anyone charges with it.
    friend.look()
    status, code, _ = friend.send("POST", "cdrs", BILL)
    assert (status, code) == (200, 1000)
    [bill] = bills(owner)
    assert (bill.number, bill.problems, float(bill.expected_net)) == ("b1", [], 10)
    assert (bill.partner, bill.unchecked) == ("Two", None)
    assert (str(bill.card_id), str(bill.vehicle_id)) == (mine["id"], van["id"])
    # It gets the address of what was saved, and the same one if it isn't sure.
    first, again = (friend.answer("POST", "cdrs", BILL).headers["Location"] for _ in range(2))
    assert first == again
    assert first.startswith("http://partners.test/ocpi/2.2.1/yours/cdrs/")
    assert friend.send("GET", first.split("/yours/")[1])[2]["total_cost"] == BILL["total_cost"]
    assert friend.send("GET", "cdrs/x")[:2] == (404, 2003)
    # But none changes.
    other = {**BILL, "total_cost": {"excl_vat": 9}}
    assert friend.send("POST", "cdrs", other)[1] == 2001
    # And none is lost with the card or the vehicle.
    one.call("DELETE", f"/cards/{mine['id']}", 204)
    one.call("DELETE", f"/vehicles/{van['id']}", 204)
    [bill] = bills(owner)
    assert (bill.card_id, bill.vehicle_id) == (None, None)


@pytest.mark.parametrize(
    ("change", "problems"),
    [
        ({"total_cost": {"excl_vat": 10.5}}, ["total"]),
        # The net amount is right, the tax isn't.
        ({"total_cost": {"excl_vat": 10.0, "incl_vat": 13.0}}, ["total"]),
        ({"total_energy": 25.0}, ["energy"]),
        ({"end_date_time": "2027-01-05T08:00:00Z"}, ["time"]),
        ({"cdr_token": {**DRIVER["cdr_token"], "uid": "NOBODYS"}}, ["card"]),  # type: ignore[dict-item]
        (
            {
                "tariffs": [
                    {**PRICES, "elements": [{"price_components": [
                        {"type": "ENERGY", "price": 1, "vat": 19.0, "step_size": 1}
                    ]}]}
                ],
                "total_cost": {"excl_vat": 20.0},
            },
            ["prices"],
        ),
    ],
)  # fmt: skip
def test_a_bill_that_is_wrong(
    one: Network, friend: Friend, owner: Engine, change: Any, problems: list[str]
) -> None:
    card(one)
    friend.look()
    friend.send("PUT", "tariffs/DE/TWO/T1", PRICES)
    # It is taken all the same.
    assert friend.send("POST", "cdrs", {**BILL, **change})[1] == 1000
    [bill] = bills(owner)
    assert bill.problems == problems


def test_a_bill_is_taken_back(one: Network, friend: Friend, owner: Engine) -> None:
    card(one)
    friend.look()
    for body in (
        BILL,
        BACK,
        {**BACK, "id": "B2-C", "credit_reference_id": "B2"},
        {**BACK, "id": "B1-D", "total_cost": {"excl_vat": -9}},
        {**BACK, "id": "B1-E", "credit_reference_id": "B1-C"},
    ):
        assert friend.send("POST", "cdrs", body)[1] == 1000
    assert [(bill.number, bill.credits, bill.problems) for bill in bills(owner)] == [
        ("b1", None, []),
        ("b1-c", "b1", []),
        ("b2-c", "b2", ["takes_back_nothing"]),
        ("b1-d", "b1", ["total"]),
        ("b1-e", "b1-c", ["takes_back_nothing"]),
    ]


def test_what_cannot_be_checked_says_so(friend: Friend, owner: Engine) -> None:
    by_day = {
        "price_components": PRICES["elements"][0]["price_components"],
        "restrictions": {"end_time": "20:00"},
    }
    bill = {**BILL, "tariffs": [{**PRICES, "elements": [by_day]}]}
    friend.send("POST", "cdrs", bill)
    assert (bills(owner)[0].unchecked, bills(owner)[0].expected_net) == ("time_zone", None)
    # Now we know where it is.
    friend.send("PUT", "locations/DE/TWO/Loc1", LOCATION)
    friend.send("POST", "cdrs", {**bill, "id": "B2"})
    assert bills(owner)[1].unchecked is None


def test_somebody_elses_bills(friend: Friend, owner: Engine) -> None:
    assert friend.send("POST", "cdrs", {**BILL, "party_id": "ABC"})[:2] == (200, 2001)
    assert friend.send("POST", "cdrs", {**BILL, "total_energy": None})[1] == 2001
    assert bills(owner) == []


def test_what_got_lost_is_fetched(
    api: Api, owner: Engine, friend: Friend, monkeypatch: pytest.MonkeyPatch
) -> None:
    has: list[Any] = [{**BILL, "total_time": "long"}, BILL]
    asked: list[str] = []

    async def ask(method: str, url: str, token: str, body: Any, headers: Any) -> Any:
        if "cdrs" not in url or "date_from=" not in url:
            raise PartnerError("not now")
        asked.append(url.split("date_from=")[1].split("&")[0])
        return has if "offset=0" in url else []

    roaming = api._app.state.roaming
    monkeypatch.setattr(roaming, "ask", ask)
    portal = api._client.portal
    assert portal

    def fetch() -> None:
        with owner.begin() as db:
            db.execute(text("UPDATE partners SET cdrs_at = now()"))
        portal.call(Reader(api._app.state.sessions, roaming).go_on)

    fetch()
    assert [bill.number for bill in bills(owner)] == ["b1"]
    asked.clear()
    # One of them can't be used, so it asks from the same time on.
    fetch()
    before = set(asked)
    asked.clear()
    has.pop(0)
    fetch()
    assert set(asked) == before
    asked.clear()
    fetch()
    assert min(asked) > min(before)
    assert len(bills(owner)) == 1
