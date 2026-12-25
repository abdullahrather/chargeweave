"""Vehicles, their cards, and the sessions they remember."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import text

from .conftest import Api
from .test_gateway import Charger, Setup, setup
from .test_rebuild import run

__all__ = ["setup"]


@pytest.fixture
def mira(api: Api) -> str:
    return api.account("mira@example.com")


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


def test_adding_changing_and_deleting_vehicles(api: Api, mira: str, base: str) -> None:
    site = api.post(f"{base}/sites", 201, mira, name="Depot", address="Kiel")["id"]
    details = {"plate": " ki-nl 7 ", "battery_kwh": 75, "site_id": site, "keeps_percent": 40}
    van = api.post(f"{base}/vehicles", 201, mira, name="Van 10", **details)
    path = f"{base}/vehicles/{van['id']}"
    assert van == {
        "id": van["id"],
        "name": "Van 10",
        "plate": "KI-NL 7",
        "battery_kwh": 75,
        "keeps_percent": 40,
        "site_id": site,
        "site": "Depot",
        "cards": [],
        "timetable": None,
        "leaves_at": None,
        "charging": None,
    }
    api.post(f"{base}/vehicles", 201, mira, name="Van 9")

    def names(query: str = "") -> list[str]:
        status, vehicles = api.call("GET", f"{base}/vehicles{query}", token=mira)
        assert status == 200
        return [vehicle["name"] for vehicle in vehicles]

    assert (names(), names(f"?site_id={site}")) == (["Van 9", "Van 10"], ["Van 10"])

    # Neither the name nor the plate twice, also not by changing it.
    assert api.post(f"{base}/vehicles", 409, mira, name="Van 9")["code"] == "vehicle_known"
    same = api.post(f"{base}/vehicles", 409, mira, name="My plate", plate="KI-NL 7")
    assert same["code"] == "plate_known"
    assert api.call("PUT", path, {"name": "Van 9"}, mira)[1]["code"] == "vehicle_known"
    api.post(f"{base}/vehicles", 404, mira, name="Van 1", site_id=str(uuid4()))
    wrong = api.post(
        f"{base}/vehicles", 422, mira, name=" ", plate="", battery_kwh=0, keeps_percent=95
    )
    assert wrong["fields"].keys() == {"name", "plate", "battery_kwh", "keeps_percent"}

    # Without its site it is still there.
    assert api.call("DELETE", f"{base}/sites/{site}", token=mira)[0] == 204
    without = van | {"site_id": None, "site": None}
    assert api.call("GET", path, token=mira) == (200, without)
    same_again = {
        name: without[name] for name in ("name", "plate", "battery_kwh", "keeps_percent", "site_id")
    }
    assert api.call("PUT", path, same_again, mira) == (200, without)
    assert api.call("PUT", path, same_again | {"name": "Van X"}, mira)[1]["name"] == "Van X"
    assert api.call("DELETE", path, token=mira)[0] == 204
    assert api.call("GET", path, token=mira)[0] == 404

    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert [entry["action"] for entry in log][:5] == [
        "vehicle.deleted",
        "vehicle.changed",
        "site.deleted",
        "vehicle.added",
        "vehicle.added",
    ]


def test_a_card_belongs_to_a_vehicle(api: Api, mira: str, base: str) -> None:
    van = api.post(f"{base}/vehicles", 201, mira, name="Van 1")["id"]
    api.post(f"{base}/cards", 404, mira, number="04A1", label="Van", vehicle_id=str(uuid4()))
    card = api.post(f"{base}/cards", 201, mira, number="04A1", label="Spare", vehicle_id=van)
    assert (card["vehicle_id"], card["vehicle"]) == (van, "Van 1")
    assert api.call("GET", f"{base}/cards", token=mira) == (200, [card])
    vehicle = api.call("GET", f"{base}/vehicles/{van}", token=mira)[1]
    assert vehicle["cards"] == [{"id": card["id"], "label": "Spare"}]

    path = f"{base}/cards/{card['id']}"
    none = card | {"vehicle_id": None, "vehicle": None}
    assert api.call("PUT", path, {"label": "Spare"}, mira) == (200, none)
    body = {"label": "Spare", "vehicle_id": str(uuid4())}
    assert api.call("PUT", path, body, mira)[0] == 404
    assert api.call("PUT", path, body | {"vehicle_id": van}, mira) == (200, card)
    # The card outlives the vehicle.
    assert api.call("DELETE", f"{base}/vehicles/{van}", token=mira)[0] == 204
    assert api.call("GET", f"{base}/cards", token=mira) == (200, [none])


def give_card(setup: Setup, vehicle: str | None) -> None:
    """The one card there is."""
    [card] = setup.api.call("GET", f"{setup.base}/cards", token=setup.token)[1]
    path = f"{setup.base}/cards/{card['id']}"
    body = {"label": card["label"], "vehicle_id": vehicle}
    assert setup.api.call("PUT", path, body, setup.token)[0] == 200


def test_a_session_remembers_its_vehicle(setup: Setup) -> None:
    def sessions(query: str = "") -> list[tuple[str | None, bool]]:
        url = f"{setup.base}/charging-sessions{query}"
        status, found = setup.api.call("GET", url, token=setup.token)
        assert status == 200
        return [(session["vehicle"], session["ended_at"] is None) for session in found]

    one, two = (
        setup.api.post(f"{setup.base}/vehicles", 201, setup.token, name=name)["id"]
        for name in ("Van 1", "Van 2")
    )
    give_card(setup, one)

    async def scenario() -> None:
        async with setup.connect() as socket:
            charger = Charger(socket)

            async def start(minute: int) -> int:
                started = {"connectorId": 1, "idTag": "04a1", "meterStart": 0}
                at = f"2026-12-23T10:{minute}:00Z"
                answer = await charger.call("StartTransaction", started | {"timestamp": at})
                return int(answer["transactionId"])

            first = await start(10)
            assert await asyncio.to_thread(sessions) == [("Van 1", True)]
            stopped = {"transactionId": first, "meterStop": 5, "timestamp": "2026-12-23T10:20:00Z"}
            await charger.call("StopTransaction", stopped)
            # The session that is over stays with the first van, the one going on moves too.
            await start(30)
            await asyncio.to_thread(give_card, setup, two)
            assert await asyncio.to_thread(sessions) == [("Van 2", True), ("Van 1", False)]

    setup.run(scenario)
    assert sessions(f"?vehicle_id={one}") == [("Van 1", False)]
    status, [_, second] = setup.api.call("GET", f"{setup.base}/vehicles", token=setup.token)
    assert (status, second["charging"]["station_id"]) == (200, setup.station["id"])
    # No message says whose the card was, so that is no difference.
    assert run(setup) == []

    give_card(setup, None)
    assert sessions() == [(None, True), ("Van 1", False)]
    setup.api.call("DELETE", f"{setup.base}/vehicles/{one}", token=setup.token)
    assert sessions() == [(None, True), (None, False)]


def test_a_card_that_comes_later_brings_the_vehicle(setup: Setup) -> None:
    """In OCPP 2.0.1 a car may be plugged in before anyone holds a card to the station."""
    van = setup.api.post(f"{setup.base}/vehicles", 201, setup.token, name="Van 1")["id"]
    give_card(setup, van)
    with setup.owner.begin() as db:
        db.execute(
            text(
                "INSERT INTO charging_sessions"
                " (organisation_id, station_id, transaction_id, started_at)"
                " SELECT organisation_id, id, '1', now() FROM stations"
            )
        )
        vehicle = text("SELECT vehicle_id::text FROM charging_sessions")
        assert db.scalar(vehicle) is None
        db.execute(text("UPDATE charging_sessions SET card_number = '04A1'"))
        assert db.scalar(vehicle) == van
