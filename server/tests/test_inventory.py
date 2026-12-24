from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave import inventory
from chargeweave.security import hash_token

from .conftest import Api


@pytest.fixture
def mira(api: Api) -> str:
    return api.account("mira@example.com")


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


def test_sites_and_their_stations(api: Api, mira: str, base: str) -> None:
    harbour = api.post(f"{base}/sites", 201, mira, name=" Harbour ", address="Kai 1, Kiel")
    assert (harbour["name"], harbour["address"]) == ("Harbour", "Kai 1, Kiel")
    depot = api.post(f"{base}/sites", 201, mira, name="Depot", address="Kiel")
    empty = api.post(f"{base}/sites", 422, mira, name="Depot", address=" ")
    assert empty["fields"] == {"address": "required"}
    site = f"{base}/sites/{harbour['id']}"
    assert api.call("GET", site, token=mira) == (200, harbour)

    one = api.post(f"{site}/stations", 201, mira, name="One", identity="CW-1")
    two = api.post(f"{base}/sites/{depot['id']}/stations", 201, mira, name="Two", identity="CW-2")
    assert api.post(f"{site}/stations", 409, mira, name="Three", identity="CW-2")["code"] == (
        "identity_taken"
    )
    password = one.pop("password")
    two.pop("password")
    assert 16 <= len(password) <= 40  # what OCPP allows
    assert api.call("GET", f"{base}/stations", token=mira) == (200, [one, two])
    assert api.call("GET", f"{base}/stations?site_id={depot['id']}", token=mira) == (200, [two])
    both = f"{base}/stations?site_id={depot['id']}&site_id={harbour['id']}"
    assert api.call("GET", both, token=mira) == (200, [one, two])
    assert api.call("GET", f"{base}/stations/{one['id']}", token=mira) == (200, one)
    listed = api.call("GET", f"{base}/sites", token=mira)[1]
    assert [(s["name"], s["stations"]) for s in listed] == [("Depot", 1), ("Harbour", 1)]

    change = {"name": "Old harbour", "address": "Kiel"}
    assert api.call("PATCH", site, change, mira) == (
        200,
        change
        | {
            "id": harbour["id"],
            "position": None,
            "stay": None,
            "tariff": {"on_top": 0, "fed_in": 0},
            "guest_reserve": None,
            "roaming": None,
        },
    )
    renamed = api.call("PATCH", f"{base}/stations/{one['id']}", {"name": "Uno"}, mira)
    assert renamed == (200, one | {"name": "Uno"})

    status, problem = api.call("DELETE", site, token=mira)
    assert (status, problem["code"]) == (409, "site_not_empty")
    assert api.call("DELETE", f"{base}/stations/{one['id']}", token=mira)[0] == 204
    assert api.call("DELETE", site, token=mira)[0] == 204
    assert api.call("GET", site, token=mira)[0] == 404


def test_names_are_sorted_as_people_read_them(api: Api, mira: str, base: str) -> None:
    names = ["bay 2", "Bay 10", "Bucht 1", "Übergabe", "Zufahrt"]
    for name in reversed(names):
        site = api.post(f"{base}/sites", 201, mira, name=name, address="Kiel")["id"]
        identity = f"CW-{names.index(name)}"
        api.post(f"{base}/sites/{site}/stations", 201, mira, name=name, identity=identity)
    for path in ("sites", "stations"):
        assert [row["name"] for row in api.call("GET", f"{base}/{path}", token=mira)[1]] == names


def test_the_plan_of_a_site(api: Api, mira: str, base: str) -> None:
    site, other = (
        f"{base}/sites/{api.post(f'{base}/sites', 201, mira, name=name, address='Kiel')['id']}"
        for name in ("Depot", "Harbour")
    )
    one, two, away = (
        api.post(f"{place}/stations", 201, mira, name=name, identity=name)["id"]
        for name, place in (("One", site), ("Two", site), ("Away", other))
    )

    def arrange(**where: tuple[int, int]) -> int:
        ids = {"one": one, "two": two, "away": away}
        stations = [
            {"station_id": ids[name], "column": column, "row": row}
            for name, (column, row) in where.items()
        ]
        return api.call("PUT", f"{site}/plan", {"stations": stations}, mira)[0]

    def spots() -> list[Any]:
        stations = api.call("GET", f"{base}/stations?site_id={site.split('/')[-1]}", token=mira)[1]
        return [
            station["spot"] and tuple(station["spot"][name] for name in ("column", "row"))
            for station in stations
        ]

    assert spots() == [None, None]
    assert arrange(one=(0, 0), two=(3, 1)) == 204
    assert spots() == [(0, 0), (3, 1)]
    assert arrange(one=(3, 1), two=(0, 0)) == 204
    assert spots() == [(3, 1), (0, 0)], "they changed places"
    assert arrange(one=(3, 1)) == 204
    assert spots() == [(3, 1), None]
    assert arrange(one=(1, 1), two=(1, 1)) == 422
    assert arrange(one=(40, 0)) == 422
    assert arrange(one=(0, 0), away=(1, 0)) == 404
    assert spots() == [(3, 1), None]
    # What changes nothing isn't worth a line in the history.
    assert arrange(one=(3, 1)) == 204
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert sum(entry["action"] == "site.arranged" for entry in log) == 3


def test_a_site_has_a_position_on_the_map(api: Api, mira: str, base: str) -> None:
    kiel = {"latitude": 54.3233, "longitude": 10.1394}
    site = api.post(f"{base}/sites", 201, mira, name="Depot", address="Kiel", position=kiel)
    path = f"{base}/sites/{site['id']}"
    assert site["position"] == kiel
    nothing = dict.fromkeys(("free", "charging", "busy", "out_of_order", "offline"), 0)
    listed = api.call("GET", f"{base}/sites", token=mira)[1]
    assert listed == [site | {"stations": 0, "points": nothing}]

    # Who doesn't know about positions doesn't remove them.
    named = {"name": "Yard", "address": "Kiel"}
    assert api.call("PATCH", path, named, mira)[1]["position"] == kiel
    for wrong in ({"latitude": 91, "longitude": 0}, {"latitude": 0, "longitude": 181}):
        assert api.call("PATCH", path, named | {"position": wrong}, mira)[0] == 422
    assert api.call("PATCH", path, named | {"position": {"latitude": 1}}, mira)[0] == 422
    assert api.call("PATCH", path, named | {"position": None}, mira)[1]["position"] is None


def test_what_the_charging_points_of_a_site_do(
    api: Api, owner: Engine, mira: str, base: str
) -> None:
    def station(site: str, identity: str, online: bool, *connectors: tuple[int, int, str]) -> None:
        path = f"{base}/sites/{site}/stations"
        new = api.post(path, 201, mira, name=identity, identity=identity)["id"]
        with owner.begin() as db:
            seen = "UPDATE stations SET connection_id = uuidv7(), last_seen_at = :at WHERE id = :id"
            at = datetime.now(UTC) - (timedelta() if online else inventory.SILENCE)
            db.execute(text(seen), {"at": at, "id": new})
            for evse, connector, status in connectors:
                db.execute(
                    text(
                        "INSERT INTO connectors (organisation_id, station_id, evse, connector,"
                        " status) SELECT organisation_id, id, :evse, :connector, :status"
                        " FROM stations WHERE id = :id"
                    ),
                    {"id": new, "evse": evse, "connector": connector, "status": status},
                )

    harbour, depot = (
        api.post(f"{base}/sites", 201, mira, name=name, address="Kiel")["id"]
        for name in ("Harbour", "Depot")
    )
    # Two cables at one charging point: the one in use speaks for it, and the free one before the
    # one that doesn't work.
    station(harbour, "A", True, (1, 1, "available"), (1, 2, "charging"), (2, 1, "suspended_by_car"))
    station(harbour, "B", True, (1, 1, "faulted"), (1, 2, "available"), (2, 1, "unavailable"))
    station(harbour, "C", True, (1, 1, "faulted"))
    station(harbour, "D", False, (1, 1, "available"))
    station(harbour, "E", True)
    api.post(f"{base}/sites/{depot}/stations", 201, mira, name="F", identity="F")

    listed = api.call("GET", f"{base}/sites", token=mira)[1]
    assert {site["name"]: (site["stations"], site["points"]) for site in listed} == {
        "Harbour": (
            5,
            {"free": 1, "charging": 1, "busy": 1, "out_of_order": 2, "offline": 1},
        ),
        "Depot": (1, {"free": 0, "charging": 0, "busy": 0, "out_of_order": 0, "offline": 1}),
    }


def test_a_site_that_is_deleted_meanwhile_is_not_found(
    api: Api, mira: str, base: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def seen(*_: Any) -> None:
        """The site was still there when the server looked."""

    monkeypatch.setattr(inventory, "find_site", seen)
    api.post(f"{base}/sites/{uuid4()}/stations", 404, mira, name="One", identity="CW-1")


def test_another_organisation_can_use_the_same_identity(api: Api, mira: str) -> None:
    for name in ("Ours", "Theirs"):
        base = f"/organisations/{api.organisation(mira, name)}"
        site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
        api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")


@pytest.mark.parametrize("identity", ["", "a/b", "a:b", "a b", "ä", "x" * 49])
def test_identities_fit_into_an_address(api: Api, mira: str, base: str, identity: str) -> None:
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    answer = api.post(f"{base}/sites/{site}/stations", 422, mira, name="One", identity=identity)
    assert list(answer["fields"]) == ["identity"]


def test_only_a_hash_of_the_password_is_kept(api: Api, owner: Engine, mira: str, base: str) -> None:
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
    new = api.post(f"{base}/stations/{station['id']}/password", 200, mira)["password"]
    assert new != station["password"]
    with owner.connect() as db:
        stored = db.scalar(text("SELECT password_hash FROM stations"))
    assert stored == hash_token(new)


def test_changes_are_in_the_audit_log(api: Api, mira: str, base: str) -> None:
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
    path = f"{base}/stations/{station['id']}"
    for _ in range(2):  # the second time nothing changes, so nothing is written down
        api.call("PATCH", f"{base}/sites/{site}", {"name": "Port", "address": "Kiel"}, mira)
        api.call("PATCH", path, {"name": "Uno"}, mira)
    api.post(f"{path}/password", 200, mira)
    api.call("DELETE", path, token=mira)
    api.call("DELETE", f"{base}/sites/{site}", token=mira)
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert [(entry["action"], entry["details"]) for entry in reversed(log)][1:] == [
        ("site.created", {"name": "Harbour"}),
        ("station.created", {"name": "One"}),
        ("site.changed", {"name": "Port"}),
        ("station.renamed", {"before": "One", "after": "Uno"}),
        ("station.password_replaced", {"name": "Uno"}),
        ("station.deleted", {"name": "Uno"}),
        ("site.deleted", {"name": "Port"}),
    ]
