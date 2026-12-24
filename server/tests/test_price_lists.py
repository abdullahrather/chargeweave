"""What charging costs drivers, and since when."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from .conftest import Api

PRICES = {
    "currency": "EUR",
    "tax_percent": 19,
    "idle_free_minutes": 30,
    "parts": [
        {"kind": "start", "price": 0.35},
        {"kind": "energy", "price": 0.29, "times": {"from_time": "22:00", "until_time": "06:00"}},
        {"kind": "energy", "price": 0.49},
        {"kind": "idle", "price": 6},
    ],
}


@pytest.fixture
def mira(api: Api) -> str:
    return api.account("mira@example.com")


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


def lists(api: Api, base: str, token: str) -> dict[str, dict[str, Any]]:
    status, found = api.call("GET", f"{base}/price-lists", token=token)
    assert status == 200, found
    return {one["name"]: one for one in found}


def test_the_first_price_list_is_the_usual_one(api: Api, base: str, mira: str) -> None:
    usual = api.post(f"{base}/price-lists", 201, mira, name="Everyone", prices=PRICES)
    other = api.post(f"{base}/price-lists", 201, mira, name="Guests", prices=PRICES)
    assert (usual["usual"], other["usual"]) == (True, False)
    [version] = usual["versions"]
    assert float(version["prices"]["parts"][1]["price"]) == 0.29
    assert version["prices"]["parts"][1]["times"]["from_time"] == "22:00:00"
    again = api.post(f"{base}/price-lists", 409, mira, name="Guests", prices=PRICES)
    assert again["code"] == "price_list_known"

    path = f"{base}/price-lists/{usual['id']}"
    assert api.call("DELETE", path, token=mira)[1]["code"] == "price_list_usual"
    choice = {"price_list_id": other["id"]}
    assert api.call("PUT", f"{base}/usual-price-list", choice, mira)[0] == 204
    assert [one["usual"] for one in lists(api, base, mira).values()] == [False, True]
    assert api.call("DELETE", path, token=mira)[0] == 204
    # The last one may go, usual or not.
    assert api.call("DELETE", f"{base}/price-lists/{other['id']}", token=mira)[0] == 204
    assert lists(api, base, mira) == {}


def test_new_prices_count_later_and_old_ones_stay(api: Api, base: str, mira: str) -> None:
    made = api.post(f"{base}/price-lists", 201, mira, name="Everyone", prices=PRICES)
    path = f"{base}/price-lists/{made['id']}/versions"
    now = datetime.now(UTC)
    past = (now - timedelta(minutes=1)).isoformat()
    assert api.post(path, 409, mira, prices=PRICES, valid_from=past)["code"] == "in_the_past"
    later = (now + timedelta(days=30)).isoformat()
    dearer = PRICES | {"parts": [{"kind": "energy", "price": 0.59}]}
    found = api.post(path, 201, mira, prices=dearer, valid_from=later)
    assert [len(one["prices"]["parts"]) for one in found["versions"]] == [1, 4]
    assert api.post(path, 409, mira, prices=PRICES, valid_from=later)["code"] == "prices_known"

    new, old = found["versions"]
    assert api.call("DELETE", f"{path}/{old['id']}", token=mira)[1]["code"] == "in_the_past"
    assert api.call("DELETE", f"{path}/{new['id']}", token=mira)[0] == 204
    assert api.call("DELETE", f"{path}/{new['id']}", token=mira)[0] == 404
    assert lists(api, base, mira)["Everyone"]["versions"] == [old]
    assert len(api.post(path, 201, mira, prices=dearer)["versions"]) == 2


def test_sites_and_stations_choose(api: Api, base: str, mira: str) -> None:
    one, two = (
        api.post(f"{base}/price-lists", 201, mira, name=name, prices=PRICES)["id"]
        for name in ("One", "Two")
    )
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="Gate", identity="CW-1")
    for path in (f"{base}/sites/{site}", f"{base}/stations/{station['id']}"):
        assert api.call("PUT", f"{path}/price-list", {"price_list_id": two}, mira)[0] == 204
        assert api.call("PUT", f"{path}/price-list", {"price_list_id": site}, mira)[0] == 404
    found = lists(api, base, mira)
    assert found["Two"]["sites"] == [{"id": site, "name": "Harbour"}]
    assert found["Two"]["stations"] == [{"id": station["id"], "name": "Gate"}]
    assert found["One"]["id"] == one
    assert found["One"]["sites"] == []

    chosen = f"{base}/sites/{site}/price-list"
    assert api.call("PUT", chosen, {"price_list_id": None}, mira)[0] == 204
    assert lists(api, base, mira)["Two"]["sites"] == []
    assert api.call("DELETE", f"{base}/price-lists/{two}", token=mira)[0] == 204
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    actions = [entry["action"] for entry in log]
    assert actions[:4] == [
        "price_list.deleted",
        "price_list.unchosen",
        "price_list.chosen",
        "price_list.chosen",
    ]


def test_what_a_stop_would_cost(api: Api, base: str, mira: str) -> None:
    status, found = api.call(
        "POST",
        f"{base}/price-example",
        {
            "prices": PRICES,
            # 21:00 in Germany.
            "begins_at": "2027-01-08T20:00:00Z",
            "kwh": 40,
            "charging_minutes": 120,
            "idle_minutes": 60,
        },
        mira,
    )
    assert status == 200
    assert [(line["kind"], line["quantity"], line["amount"]) for line in found["lines"]] == [
        ("start", 1, 35),
        ("energy", 20, 580),
        ("energy", 20, 980),
        ("idle", 0.5, 300),
    ]
    assert (found["total"], found["tax"], found["currency"]) == (1895, 303, "EUR")


@pytest.mark.parametrize(
    "wrong",
    [
        {"currency": "XXX"},
        {"tax_percent": -1},
        {"parts": [{"kind": "energy", "price": -0.1}]},
        {"parts": [{"kind": "energy", "price": 0.12345}]},
        {"parts": [{"kind": "energy", "price": 1, "times": {"from_time": "22:10"}}]},
    ],
)
def test_prices_that_make_no_sense(api: Api, base: str, mira: str, wrong: dict[str, Any]) -> None:
    api.post(f"{base}/price-lists", 422, mira, name="Everyone", prices=PRICES | wrong)
