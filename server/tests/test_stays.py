"""How long cars stay and what they need."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine, text

from .conftest import Api

START = datetime(2026, 12, 24, 8, tzinfo=UTC)


class Car:
    """One that charges, and the site it is at."""

    def __init__(self, api: Api, owner: Engine) -> None:
        self.api = api
        self.token = api.account("mira@example.com")
        self.organisation = api.organisation(self.token)
        self.base = f"/organisations/{self.organisation}"
        site = api.post(f"{self.base}/sites", 201, self.token, name="Office", address="Kiel")
        assert site["stay"] is None
        self.site = f"{self.base}/sites/{site['id']}"
        station = api.post(f"{self.site}/stations", 201, self.token, name="One", identity="CW-1")[
            "id"
        ]
        with owner.begin() as db:
            session = db.scalar(
                text(
                    "INSERT INTO charging_sessions"
                    " (organisation_id, station_id, transaction_id, started_at)"
                    " VALUES (:organisation, :station, '1', :start) RETURNING id::text"
                ),
                {"organisation": self.organisation, "station": station, "start": START},
            )
        self.session = f"{self.base}/charging-sessions/{session}"

    def put(self, path: str, body: Any) -> tuple[int, Any]:
        return self.api.call("PUT", path, body, self.token)

    def wish(self) -> Any:
        return self.api.call("GET", self.session, token=self.token)[1]["wish"]


def plain(source: str) -> dict[str, Any]:
    return {"source": source, "percent": None, "level_unknown": False}


@pytest.fixture
def car(api: Api, owner: Engine) -> Car:
    return Car(api, owner)


def test_cars_want_what_is_usual_at_the_site(car: Car) -> None:
    assert car.wish() is None
    stay = {"hours": 8, "kwh": 20}
    status, site = car.put(f"{car.site}/stay", {"stay": stay})
    assert (status, site["stay"]) == (200, stay)
    assert car.wish() == {"leaves_at": "2026-12-24T16:00:00Z", "kwh": 20} | plain("site")
    car.put(f"{car.site}/stay", {"stay": stay})
    # Another change leaves it as it is.
    new = {"name": "Offices", "address": "Kiel"}
    assert car.api.call("PATCH", car.site, new, car.token)[1]["stay"] == stay
    assert car.put(f"{car.site}/stay", {"stay": None})[1]["stay"] is None
    assert car.wish() is None

    log = car.api.call("GET", f"{car.base}/audit-log", token=car.token)[1]
    assert [(entry["action"], entry["details"]) for entry in log if "stay" in entry["action"]] == [
        ("stay.removed", {"name": "Offices"}),
        ("stay.changed", {"name": "Office", "hours": "8", "kwh": "20"}),
    ]


def test_what_electricity_costs_besides(car: Car) -> None:
    path = f"{car.site}/tariff"
    status, site = car.put(path, {"on_top": 15.25, "fed_in": "8.1"})
    assert (status, site["tariff"]) == (200, {"on_top": 15.25, "fed_in": 8.1})
    for wrong in (-1, 101, 1.234, "NaN", None):
        status, problem = car.put(path, {"on_top": 15, "fed_in": wrong})
        assert (status, problem["fields"]) == (422, {"fed_in": "invalid"})
    [entry] = [
        one
        for one in car.api.call("GET", f"{car.base}/audit-log", token=car.token)[1]
        if one["action"] == "tariff.changed"
    ]
    assert entry["details"] == {"name": "Office", "on_top": "15.25", "fed_in": "8.10"}


def test_a_driver_can_want_something_else(car: Car, owner: Engine) -> None:
    car.put(f"{car.site}/stay", {"stay": {"hours": 8, "kwh": 20}})
    leaves_at = (datetime.now(UTC) + timedelta(hours=3)).replace(microsecond=0)
    wish = {"leaves_at": leaves_at.isoformat().replace("+00:00", "Z"), "kwh": 35}
    status, session = car.put(f"{car.session}/wish", {"wish": wish})
    assert (status, session["wish"]) == (200, wish | plain("hand"))
    assert car.wish() == wish | plain("hand")
    assert car.put(f"{car.session}/wish", {"wish": None})[1]["wish"]["source"] == "site"

    car.put(f"{car.session}/wish", {"wish": wish})
    with owner.begin() as db:
        db.execute(text("UPDATE charging_sessions SET ended_at = now()"))
    assert car.wish() is None
    status, problem = car.put(f"{car.session}/wish", {"wish": wish})
    assert (status, problem["code"]) == (409, "session_over")


@pytest.mark.parametrize(
    ("hours", "kwh", "wrong"),
    [(-1, 20, "leaves_at"), (24 * 8, 20, "leaves_at"), (3, 0, "kwh"), (3, 501, "kwh")],
)
def test_a_wish_has_to_make_sense(car: Car, hours: int, kwh: int, wrong: str) -> None:
    leaves_at = (datetime.now(UTC) + timedelta(hours=hours)).isoformat()
    status, problem = car.put(f"{car.session}/wish", {"wish": {"leaves_at": leaves_at, "kwh": kwh}})
    assert (status, problem["fields"]) == (422, {wrong: "invalid"})
    assert car.wish() is None
