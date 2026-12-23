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
    assert api.call("GET", f"{base}/stations/{one['id']}", token=mira) == (200, one)
    listed = api.call("GET", f"{base}/sites", token=mira)[1]
    assert [(s["name"], s["stations"]) for s in listed] == [("Depot", 1), ("Harbour", 1)]

    change = {"name": "Old harbour", "address": "Kiel"}
    assert api.call("PATCH", site, change, mira) == (
        200,
        change | {"id": harbour["id"], "position": None},
    )
    renamed = api.call("PATCH", f"{base}/stations/{one['id']}", {"name": "Uno"}, mira)
    assert renamed == (200, one | {"name": "Uno"})

    status, problem = api.call("DELETE", site, token=mira)
    assert (status, problem["code"]) == (409, "site_not_empty")
    assert api.call("DELETE", f"{base}/stations/{one['id']}", token=mira)[0] == 204
    assert api.call("DELETE", site, token=mira)[0] == 204
    assert api.call("GET", site, token=mira)[0] == 404


def test_a_site_has_a_position_on_the_map(api: Api, mira: str, base: str) -> None:
    kiel = {"latitude": 54.3233, "longitude": 10.1394}
    site = api.post(f"{base}/sites", 201, mira, name="Depot", address="Kiel", position=kiel)
    path = f"{base}/sites/{site['id']}"
    assert site["position"] == kiel
    assert api.call("GET", f"{base}/sites", token=mira)[1] == [site | {"stations": 0}]

    # Who doesn't know about positions doesn't remove them.
    named = {"name": "Yard", "address": "Kiel"}
    assert api.call("PATCH", path, named, mira)[1]["position"] == kiel
    for wrong in ({"latitude": 91, "longitude": 0}, {"latitude": 0, "longitude": 181}):
        assert api.call("PATCH", path, named | {"position": wrong}, mira)[0] == 422
    assert api.call("PATCH", path, named | {"position": {"latitude": 1}}, mira)[0] == 422
    assert api.call("PATCH", path, named | {"position": None}, mira)[1]["position"] is None


def test_a_site_that_is_deleted_meanwhile_is_not_found(
    api: Api, mira: str, base: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def seen(*_: Any) -> None:
        """The site was still there when the server looked."""

    monkeypatch.setattr(inventory, "_site", seen)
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
