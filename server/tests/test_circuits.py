from typing import Any
from uuid import uuid4

import pytest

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
    assert row == {"id": row["id"], "parent_id": main["id"], "name": "Row A", "amps": 63}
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
