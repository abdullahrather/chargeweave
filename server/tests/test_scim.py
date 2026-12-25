"""An organisation's identity provider says who its members are."""

import time
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.scim import USER, patched

from .conftest import Api
from .identity_provider import IdentityProvider
from .test_sso import (
    JONAS,
    LENA,
    MIRA,
    base,
    connect,
    members,
    mira,
    prove,
    provider,
    records,
    settings,
    sign_in,
    sso,
)

__all__ = ["base", "mira", "provider", "records", "sso"]  # fixtures
MESSAGES = "urn:ietf:params:scim:api:messages:2.0:"


class Directory:
    """What the provider does."""

    def __init__(self, api: Api, token: str) -> None:
        self.api, self.token = api, token

    def call(self, method: str, path: str, want: int, body: Any = None) -> Any:
        status, answer = self.api.call(method, f"/scim/v2/{path}", body, self.token)
        assert status == want, answer
        if status >= 400:
            assert answer["schemas"] == [f"{MESSAGES}Error"]
            assert answer["status"] == str(status)
        return answer

    def add(self, email: str = LENA, want: int = 201, **more: Any) -> Any:
        """Like Microsoft Entra ID."""
        user = {
            "schemas": [USER, "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"],
            "externalId": f"id-{email}",
            "userName": email,
            "active": True,
            "emails": [{"primary": True, "type": "work", "value": email}],
            "meta": {"resourceType": "User"},
            "name": {"formatted": "Lena Brandt", "familyName": "Brandt", "givenName": "Lena"},
            "title": "Dispatcher",
        }
        return self.call("POST", "Users", want, user | more)

    def change(self, user: Any, *operations: Any, want: int = 200) -> Any:
        body = {"schemas": [f"{MESSAGES}PatchOp"], "Operations": list(operations)}
        return self.call("PATCH", f"Users/{user['id']}", want, body)

    def switch(self, user: Any, active: bool, want: int = 200) -> Any:
        # Microsoft writes it as a text.
        operation = {"op": "Replace", "path": "active", "value": str(active)}
        return self.change(user, operation, want=want)


@pytest.fixture
def directory(api: Api, sso: str, mira: str) -> Directory:
    return Directory(api, api.post(f"{sso}/sso/scim-token", 201, mira)["token"])


def history(api: Api, base: str, mira: str) -> list[tuple[str, Any]]:
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert all(one["actor"] is None for one in log if one["action"].startswith("directory.a"))
    return [(one["action"], one["details"]) for one in log]


def test_somebody_comes_and_goes(
    api: Api, sso: str, mira: str, provider: IdentityProvider, directory: Directory
) -> None:
    lena = directory.add()
    assert (lena["userName"], lena["active"], lena["externalId"]) == (LENA, True, f"id-{LENA}")
    assert "title" not in lena
    assert lena["meta"]["location"] == f"http://localhost:8400/scim/v2/Users/{lena['id']}"
    assert members(api, mira, sso)[LENA] == "viewer"
    assert history(api, sso, mira)[0] == ("directory.added", {"email": LENA, "role": "viewer"})
    signed_in = sign_in(api, provider)
    assert signed_in["user"]["name"] == "Lena Brandt"
    # She can sign in with a password, too.
    api.post("/auth/forgot-password", 202, email=LENA)
    token = api.outbox.last_token(LENA)
    api.post("/auth/reset-password", 204, token=token, password="a new password")
    session = api.post("/auth/sign-in", 200, email=LENA, password="a new password")["token"]
    signed_in = sign_in(api, provider)
    assert api.call("GET", sso, token=session)[0] == 200

    assert directory.switch(lena, False)["active"] is False
    assert LENA not in members(api, mira, sso)
    assert api.me(signed_in["token"]) == 401
    assert api.call("GET", sso, token=session)[0] == 404
    assert history(api, sso, mira)[0] == ("directory.removed", {"email": LENA})
    # The provider's own sign-in doesn't get her in again.
    assert sign_in(api, provider, want=403)["code"] == "sso_not_member"
    directory.switch(lena, False)
    # Not said is not switched on.
    directory.call("PUT", f"Users/{lena['id']}", 200, {"userName": LENA})
    refused = directory.change(lena, {"op": "remove", "path": "active"}, want=400)
    assert refused["scimType"] == "mutability"
    assert LENA not in members(api, mira, sso)

    directory.switch(lena, True)
    assert sign_in(api, provider)["user"]["id"] == signed_in["user"]["id"]
    directory.call("DELETE", f"Users/{lena['id']}", 204)
    directory.call("GET", f"Users/{lena['id']}", 404)
    directory.call("DELETE", f"Users/{lena['id']}", 404)
    assert list(members(api, mira, sso)) == [MIRA]


def test_only_whom_the_provider_sent_gets_in(
    api: Api, sso: str, mira: str, provider: IdentityProvider, directory: Directory
) -> None:
    assert sign_in(api, provider, want=403)["code"] == "sso_not_member"
    # Owners can still invite.
    api.post(f"{sso}/invitations", 202, mira, email=LENA, role="operator")
    sign_in(api, provider)
    assert members(api, mira, sso)[LENA] == "operator"
    # Without it, the provider's sign-in is enough again.
    assert api.call("DELETE", f"{sso}/sso/scim-token", token=mira)[0] == 204
    provider.claims["sub"] = "person-j"
    sign_in(api, provider, JONAS)


def test_finding_somebody(directory: Directory) -> None:
    lena, jonas = directory.add(), directory.add(JONAS)

    def found(query: str) -> list[str]:
        answer = directory.call("GET", f"Users?{query}", 200)
        assert answer["schemas"] == [f"{MESSAGES}ListResponse"]
        assert answer["itemsPerPage"] == len(answer["Resources"])
        return [str(answer["totalResults"]), *(one["id"] for one in answer["Resources"])]

    assert found("") == ["2", lena["id"], jonas["id"]]
    assert found("startIndex=2&count=1") == ["2", jonas["id"]]
    assert found("count=0") == ["2"]
    assert found("startIndex=0&count=-1") == ["2"]
    assert found(f'filter=userName eq "{LENA.upper()}"') == ["1", lena["id"]]
    assert found(f'filter=externalId Eq "id-{JONAS}"') == ["1", jonas["id"]]
    assert found('filter=userName eq "nobody\\"\\u0000"') == ["0"]
    assert directory.call("GET", f"Users/{lena['id']}", 200) == lena
    for wrong in ('title eq "x"', "userName sw x", 'userName eq "\\x"', 'a eq "b" or c eq "d"'):
        answer = directory.call("GET", f"Users?filter={wrong}", 400)
        assert answer["scimType"] == "invalidFilter"
    directory.call("GET", "Users?count=many", 400)
    query = {"filter": f'userName eq "{LENA}"', "attributes": ["userName", "name.givenName"]}
    for path in (".search", "Users/.search"):
        [one] = directory.call("POST", path, 200, query)["Resources"]
        assert one == {name: lena[name] for name in ("schemas", "id", "userName", "name", "meta")}
    [one] = directory.call("GET", "Users?count=1&excludedAttributes=emails,roles", 200)["Resources"]
    assert one == {name: value for name, value in lena.items() if name not in ("emails", "roles")}
    assert "name" not in directory.call("GET", f"Users/{lena['id']}?attributes=active", 200)
    directory.call("POST", ".search", 400, {"attributes": 5})
    directory.call("GET", "Users/nonsense", 404)
    assert directory.call("GET", "ServiceProviderConfig", 200)["patch"] == {"supported": True}


def test_what_there_is(directory: Directory) -> None:
    for path, id in (("Schemas", USER), ("ResourceTypes", "User")):
        [one] = directory.call("GET", path, 200)["Resources"]
        assert one == directory.call("GET", f"{path}/{id}", 200)
        assert one["meta"]["location"] == f"http://localhost:8400/scim/v2/{path}/{id}"
        directory.call("GET", f"{path}/Group", 404)
    # There are no groups.
    directory.call("GET", "Groups", 404)
    directory.call("GET", "Groups/x", 404)


def test_roles(api: Api, sso: str, mira: str, directory: Directory) -> None:
    role = api.post(f"{sso}/roles", 201, mira, name="Night shift", permissions=[])["own_role"]
    lena = directory.add(roles=[{"primary": True, "value": "Operator"}])
    assert members(api, mira, sso)[LENA] == "operator"

    def give(name: str, want: int = 200) -> Any:
        path = 'roles[primary eq "True"].value'
        return directory.change(lena, {"op": "Add", "path": path, "value": name}, want=want)

    give("night shift")
    assert members(api, mira, sso)[LENA] == "own"
    changed = {"before": "operator", "after": "own", "own_after": "Night shift", "email": LENA}
    assert history(api, sso, mira)[0] == ("directory.role_changed", changed)
    assert api.call("DELETE", f"{sso}/roles/{role['id']}", token=mira)[0] == 409
    give("technician")
    count = len(history(api, sso, mira))
    give("technician")
    assert len(history(api, sso, mira)) == count
    for wrong in ("owner", "Boss"):
        assert give(wrong, 400)["scimType"] == "invalidValue"
    two = [{"value": "viewer"}, {"value": "operator"}]
    directory.add(JONAS, 400, roles=two)
    # Nothing is half done.
    assert members(api, mira, sso) == {LENA: "technician", MIRA: "owner"}
    # Without a role there, the one here stays.
    directory.change(lena, {"op": "remove", "path": "roles"})
    assert members(api, mira, sso)[LENA] == "technician"


def test_somebody_new_needs_a_role(
    api: Api, sso: str, mira: str, provider: IdentityProvider, directory: Directory
) -> None:
    connect(api, mira, sso, provider, new_people=None)
    assert "Give a role" in directory.add(want=400)["detail"]
    directory.add(roles=[{"value": "viewer"}])
    api.post(f"{sso}/invitations", 202, mira, email=JONAS, role="technician")
    directory.add(JONAS)
    assert members(api, mira, sso) == {JONAS: "technician", LENA: "viewer", MIRA: "owner"}
    assert api.call("GET", f"{sso}/invitations", token=mira)[1] == []


def test_somebody_who_is_a_member_already(
    api: Api, sso: str, mira: str, directory: Directory
) -> None:
    api.join(mira, sso.split("/")[-1], LENA, "technician")
    count = len(history(api, sso, mira))
    directory.add()
    assert members(api, mira, sso)[LENA] == "technician"
    assert len(history(api, sso, mira)) == count


def test_the_last_owner_stays(api: Api, sso: str, mira: str, directory: Directory) -> None:
    owner = directory.add(MIRA, roles=[{"value": "viewer"}])
    assert members(api, mira, sso)[MIRA] == "owner"
    assert directory.switch(owner, False, 409)["scimType"] == "mutability"
    directory.call("DELETE", f"Users/{owner['id']}", 409)
    assert directory.call("GET", f"Users/{owner['id']}", 200)["active"] is True
    lena = directory.add()
    ids = {one["email"]: one["user_id"] for one in api.call("GET", f"{sso}/members", token=mira)[1]}
    path = f"{sso}/members/{ids[LENA]}"
    assert api.call("PATCH", path, {"role": "owner"}, mira)[0] == 204
    directory.switch(owner, False)
    assert api.call("GET", sso, token=mira)[0] == 404
    directory.switch(lena, False, 409)


def test_only_in_the_domains(
    api: Api, sso: str, mira: str, directory: Directory, records: dict[str, list[str]]
) -> None:
    api.account("ceo@other.example")
    for email in ("ceo@other.example", "lena@sub.nordlicht.example", "lena"):
        assert directory.add(email, 400)["scimType"] == "invalidValue"
    # Whoever is off there gets in nowhere, so the address doesn't matter yet.
    ceo = directory.add("ceo@other.example", active=False)
    directory.switch(ceo, True, 400)
    lena = directory.add()
    [domain] = settings(api, mira, sso)["domains"]
    assert api.call("DELETE", f"{sso}/sso/domains/{domain['id']}", token=mira)[0] == 204
    # Taking away always works.
    directory.switch(lena, False)
    directory.switch(lena, True, 400)
    prove(api, mira, sso, records)
    directory.switch(lena, True)


def test_two_with_the_same_name(directory: Directory) -> None:
    lena = directory.add()
    assert directory.add(LENA.upper(), 409)["scimType"] == "uniqueness"
    same_address = [{"value": LENA}]
    assert directory.add("other", 409, emails=same_address)["scimType"] == "uniqueness"
    jonas = directory.add(JONAS)
    directory.change(jonas, {"op": "replace", "path": "userName", "value": LENA}, want=409)
    user = {"userName": LENA, "externalId": "new", "emails": same_address}
    replaced = directory.call("PUT", f"Users/{lena['id']}", 200, user)
    assert (replaced["externalId"], replaced["active"]) == ("new", True)
    assert "name" not in replaced


def test_an_account_that_somebody_else_prepared(api: Api, directory: Directory) -> None:
    api.sign_up(LENA, "known to the thief")
    directory.add()
    api.post("/auth/sign-in", 401, email=LENA, password="known to the thief")


def test_the_token(api: Api, sso: str, mira: str, directory: Directory, owner: Engine) -> None:
    lena = directory.add()
    found = settings(api, mira, sso)
    assert found["scim_url"] == "http://localhost:8400/scim/v2"
    assert directory.token.startswith(found["scim"]["begins"])
    assert found["scim"]["last_used_at"]
    assert directory.token not in str(found)
    old, directory.token = directory.token, api.post(f"{sso}/sso/scim-token", 201, mira)["token"]
    for wrong in (old, "x", mira, ""):
        Directory(api, wrong).call("GET", "Users", 401)
    # It is good for nothing else, and what it knew stays.
    assert api.me(directory.token) == 401
    directory.call("GET", f"Users/{lena['id']}", 200)

    assert api.call("DELETE", f"{sso}/sso/scim-token", token=mira)[0] == 204
    assert api.call("DELETE", f"{sso}/sso/scim-token", token=mira)[0] == 404
    directory.call("GET", "Users", 401)
    assert settings(api, mira, sso)["scim"] is None
    assert members(api, mira, sso)[LENA] == "viewer"
    log = [action for action, _ in history(api, sso, mira)]
    assert (log[0], log.count("directory.on")) == ("directory.off", 2)
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM scim_users")) == 0


def test_long_nonsense_is_read_quickly(directory: Directory) -> None:
    lena = directory.add()
    began = time.monotonic()
    for path in ("emails[type eq " + " " * 5_000 + ".", 'emails[type eq "' + "a " * 100_000):
        directory.change(lena, {"op": "replace", "path": path, "value": "x"}, want=400)
    assert time.monotonic() - began < 2


def test_another_organisation_sees_nothing(api: Api, mira: str, directory: Directory) -> None:
    lena = directory.add()
    theirs = f"/organisations/{api.organisation(mira, 'Theirs')}"
    other = Directory(api, api.post(f"{theirs}/sso/scim-token", 201, mira)["token"])
    assert other.call("GET", "Users", 200)["totalResults"] == 0
    other.call("GET", f"Users/{lena['id']}", 404)
    other.switch(lena, False, 404)
    other.call("DELETE", f"Users/{lena['id']}", 404)
    # The domain isn't theirs.
    other.add(want=400, roles=[{"value": "viewer"}])


def test_what_cannot_be_read(directory: Directory) -> None:
    lena = directory.add()
    for body in ({}, {"userName": ""}, {"userName": 5}, {"userName": "a\x00"}, {"userName": "a"}):
        directory.call("POST", "Users", 400, body)
    directory.call("POST", "Users", 400, [])
    directory.call("POST", "Users", 400, b"{")
    for operation in (
        {"op": "move", "path": "active"},
        {"op": "remove"},
        {"op": "replace", "value": "x"},
        {"op": "replace", "path": 5, "value": "x"},
        {"op": "replace", "path": "emails[", "value": "x"},
        {"op": "replace", "path": "active.value", "value": "x"},
        {"op": "replace", "path": "active", "value": "perhaps"},
        {"op": "replace", "path": "emails", "value": 5},
        {"op": "add", "path": "name", "value": 5},
        {"op": "remove", "path": "userName"},
        "x",
    ):
        directory.change(lena, operation, want=400)
    directory.call("PATCH", f"Users/{lena['id']}", 400, {})
    assert directory.call("GET", f"Users/{lena['id']}", 200) == lena


@pytest.mark.parametrize(
    ("operation", "want"),
    [
        ({"op": "replace", "value": {"active": False}}, {"active": False}),  # Okta
        ({"op": "Add", "value": {"name.givenName": "Le"}}, {"name": {"givenName": "Le", "x": 1}}),
        (
            {"op": "add", "path": "name", "value": {"familyName": "B"}},
            {"name": {"givenName": "Lena", "familyName": "B", "x": 1}},
        ),
        ({"op": "remove", "path": "name.givenName"}, {"name": {"x": 1}}),
        ({"op": "replace", "path": f"{USER}:displayName", "value": "L"}, {"displayName": "L"}),
        ({"op": "replace", "path": "displayname", "value": "L"}, {"displayName": "L"}),
        ({"op": "add", "path": "title", "value": "Boss"}, {}),
        (
            {
                "op": "add",
                "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:department",
                "value": "X",
            },
            {},
        ),
        (
            {"op": "replace", "path": 'emails[type eq "work"].value', "value": "n"},
            {"emails": [{"type": "work", "value": "n", "primary": True}]},
        ),
        (
            {"op": "replace", "path": 'emails[type eq "home"].value', "value": "h"},
            {
                "emails": [
                    {"type": "work", "value": "w", "primary": True},
                    {"type": "home", "value": "h"},
                ]
            },
        ),
        (
            {"op": "add", "path": "emails", "value": [{"value": "n", "primary": True}]},
            {"emails": [{"type": "work", "value": "w"}, {"value": "n", "primary": True}]},
        ),
        (
            {"op": "replace", "path": "emails", "value": [{"value": "n"}]},
            {"emails": [{"value": "n"}]},
        ),
        ({"op": "remove", "path": 'emails[type eq "work"]'}, {"emails": []}),
        (
            {"op": "remove", "path": 'emails[type eq "work"].primary'},
            {"emails": [{"type": "work", "value": "w"}]},
        ),
        ({"op": "remove", "path": "displayName"}, {}),
    ],
)
def test_changes(operation: Any, want: Any) -> None:
    user = {
        "active": True,
        "name": {"givenName": "Lena", "x": 1},
        "emails": [{"type": "work", "value": "w", "primary": True}],
    }
    before = str(user)
    assert patched(user, [operation]) == user | want
    assert str(user) == before
