from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from .conftest import Api


@pytest.fixture
def mira(api: Api) -> str:
    return api.account("mira@example.com")


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


@pytest.fixture
def site(api: Api, mira: str, base: str) -> str:
    site: str = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    return site


def wired(circuit: str, amps: int = 32, phases: str = "L1L2L3") -> dict[str, Any]:
    return {"wiring": {"circuit_id": circuit, "amps": amps, "phases": phases}}


def test_circuits_feed_each_other(api: Api, mira: str, base: str, site: str) -> None:
    path = f"{base}/sites/{site}/circuits"
    main = api.post(path, 201, mira, name="Main", amps=250)
    row = api.post(path, 201, mira, name="Row A", amps=63, parent_id=main["id"])
    assert row == {
        "id": row["id"],
        "parent_id": main["id"],
        "name": "Row A",
        "amps": 63,
        "building_amps": None,
        "has_meter": False,
        "measured": None,
    }
    assert api.call("GET", path, token=mira) == (200, [main, row])

    change = {"name": "Row 1", "amps": 80}
    assert api.call("PATCH", f"{base}/circuits/{row['id']}", change, mira) == (200, row | change)
    # What feeds it stays, so that no circuit can end up below itself.
    moved = change | {"parent_id": row["id"]}
    assert api.call("PATCH", f"{base}/circuits/{row['id']}", moved, mira) == (200, row | change)

    status, problem = api.call("DELETE", f"{base}/circuits/{main['id']}", token=mira)
    assert (status, problem["code"]) == (409, "circuit_in_use")
    for circuit in (row, main):
        assert api.call("DELETE", f"{base}/circuits/{circuit['id']}", token=mira)[0] == 204
    assert api.call("GET", path, token=mira) == (200, [])
    actions = [entry["action"] for entry in api.call("GET", f"{base}/audit-log", token=mira)[1]]
    assert actions[:5] == [
        "circuit.deleted",
        "circuit.deleted",
        "circuit.changed",
        "circuit.added",
        "circuit.added",
    ]


@pytest.mark.parametrize("amps", [0, -1, 6301, None])
def test_a_circuit_needs_a_limit(api: Api, mira: str, base: str, site: str, amps: Any) -> None:
    api.post(f"{base}/sites/{site}/circuits", 422, mira, name="Main", amps=amps)


def test_a_station_hangs_on_a_circuit_of_its_site(
    api: Api, mira: str, base: str, site: str
) -> None:
    station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
    del station["password"]
    assert station["wiring"] is None
    main = api.post(f"{base}/sites/{site}/circuits", 201, mira, name="Main", amps=63)["id"]
    path = f"{base}/stations/{station['id']}/wiring"
    wiring = wired(main, phases="L2L3L1")
    assert api.call("PUT", path, wiring, mira) == (200, station | wiring)
    assert api.call("GET", f"{base}/stations", token=mira) == (200, [station | wiring])
    status, problem = api.call("DELETE", f"{base}/circuits/{main}", token=mira)
    assert (status, problem["code"]) == (409, "circuit_in_use")

    depot = api.post(f"{base}/sites", 201, mira, name="Depot", address="Kiel")["id"]
    elsewhere = api.post(f"{base}/sites/{depot}/circuits", 201, mira, name="Main", amps=63)["id"]
    for unknown in (elsewhere, str(uuid4())):
        assert api.call("PUT", path, wired(unknown), mira)[0] == 404
        assert (
            api.post(
                f"{base}/sites/{site}/circuits", 404, mira, name="A", amps=16, parent_id=unknown
            )["code"]
            == "not_found"
        )
    # Cars don't charge with less than 6 A.
    for wrong in (wired(main, amps=5), wired(main, phases="L1L2"), wired(main, phases="L1L1L1")):
        assert api.call("PUT", path, wrong, mira)[0] == 422
    assert api.call("GET", f"{base}/stations", token=mira) == (200, [station | wiring])

    assert api.call("PUT", path, {"wiring": None}, mira) == (200, station)
    assert api.call("DELETE", f"{base}/circuits/{main}", token=mira)[0] == 204


def test_a_site_takes_its_circuits_along(api: Api, mira: str, base: str, site: str) -> None:
    path = f"{base}/sites/{site}/circuits"
    main = api.post(path, 201, mira, name="Main", amps=250)["id"]
    api.post(path, 201, mira, name="Row A", amps=63, parent_id=main)
    assert api.call("DELETE", f"{base}/sites/{site}", token=mira)[0] == 204
    assert api.call("GET", path, token=mira)[0] == 404


def test_a_meter_reports_what_the_building_takes(
    api: Api, owner: Engine, mira: str, base: str, site: str
) -> None:
    path = f"{base}/sites/{site}/circuits"
    main = api.post(path, 201, mira, name="Main", amps=63)
    circuit = f"{base}/circuits/{main['id']}"
    assert api.post(f"{circuit}/meter-key", 409, mira)["code"] == "no_building"
    status, changed = api.call("PUT", f"{circuit}/building", {"amps": 40}, mira)
    assert (status, changed) == (200, main | {"building_amps": 40})

    first, key = (api.post(f"{circuit}/meter-key", 200, mira)["key"] for _ in range(2))
    report = f"{circuit}/measurements"
    for wrong in ("", first, mira):
        assert api.call("POST", report, {"amps": [1, 2, 3]}, wrong)[0] == 401
    unknown = f"{base}/circuits/{uuid4()}/measurements"
    assert api.call("POST", unknown, {"amps": [1, 2, 3]}, key)[0] == 401
    for invalid in ([1, 2], [1, 2, 3, 4], [1, 2, 6301], [1, 2, "x"], None):
        assert api.call("POST", report, {"amps": invalid}, key)[0] == 422

    api.post(report, 204, key, amps=[1, 2, 3])
    api.post(report, 204, key, amps=[12.34, 0, -4])
    [shown] = api.call("GET", path, token=mira)[1]
    assert shown["has_meter"]
    assert shown["measured"]["amps"] == [12.3, 0, -4]

    # Old readings go when a new one comes, and all of them when there is no building any more.
    count = text("SELECT count(*) FROM building_readings")
    quarters = text("SELECT sum(amps), sum(readings) FROM building_quarters")
    with owner.connect() as db:
        assert tuple(db.execute(quarters).one()) == (Decimal("14.3"), 2)
    with owner.begin() as db:
        db.execute(text("UPDATE building_readings SET at = at - interval '25 hours'"))
    api.post(report, 204, key, amps=[1, 2, 3])
    with owner.connect() as db:
        assert db.scalar(count) == 1
    assert api.call("PUT", f"{circuit}/building", {"amps": None}, mira) == (200, main)
    assert api.call("POST", report, {"amps": [1, 2, 3]}, key)[0] == 401
    with owner.connect() as db:
        assert db.scalar(count) == 0
        assert db.scalar(text("SELECT count(*) FROM building_quarters")) == 0
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert [entry["action"] for entry in log[:4]] == [
        "building.removed",
        "building.key_replaced",
        "building.key_replaced",
        "building.changed",
    ]
