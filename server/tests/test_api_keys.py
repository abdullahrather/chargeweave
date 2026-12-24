from typing import Any

import pytest
from sqlalchemy import Engine, text

from .conftest import Api

MIRA, JONAS = "mira@example.com", "jonas@example.com"


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    """The address of an organisation that Mira owns."""
    return f"/organisations/{api.organisation(mira)}"


def make(api: Api, token: str, base: str, **more: Any) -> dict[str, Any]:
    body = {"name": "Import", "role": "operator", "days": 90} | more
    made: dict[str, Any] = api.post(f"{base}/api-keys", 201, token, **body)
    return made


def test_a_key_works_like_a_member_with_its_role(api: Api, mira: str, base: str) -> None:
    made = make(api, mira, base)
    key = made.pop("key")
    assert key.startswith(made["begins"])
    assert made["begins"].startswith("cwk_")
    assert (made["created_by"], made["last_used_at"]) == ("Mira", None)
    assert api.call("GET", f"{base}/api-keys", token=mira) == (200, [made])

    status, seen = api.call("GET", base, token=key)
    assert (status, seen["role"], seen["permissions"]) == (200, "operator", made["permissions"])
    site = api.post(f"{base}/sites", 201, key, name="Harbour", address="Kiel")["id"]
    api.post(f"{base}/tickets", 201, key, title="Cable is torn", site_id=site)
    assert api.call("GET", "/prices", token=key)[0] == 200
    assert api.call("PATCH", base, {"name": "Taken over"}, key)[0] == 403
    [listed] = api.call("GET", f"{base}/api-keys", token=mira)[1]
    assert listed["last_used_at"] is not None

    # The history names it, and says that it was a program.
    last, *_ = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert (last["action"], last["actor"], last["by_key"]) == ("site.created", "Import", True)
    [ticket] = api.call("GET", f"{base}/tickets", token=mira)[1]
    full = api.call("GET", f"{base}/tickets/{ticket['id']}", token=mira)[1]
    assert full["entries"][0]["by"] == "Import"


def test_a_key_is_nobody(api: Api, mira: str, base: str) -> None:
    made = make(api, mira, base)
    key, who = made["key"], made["id"]
    # It isn't signed in anywhere, and only knows its organisation.
    for method, path in (("GET", "/me"), ("GET", "/organisations"), ("POST", "/auth/sign-out")):
        assert api.call(method, path, token=key)[0] == 401
    api.post("/organisations", 401, key, name="Its own")
    other = f"/organisations/{api.organisation(mira, 'Other')}"
    assert api.call("GET", other, token=key)[0] == 404
    # It is no member: nobody can give it work, change its role or make it an owner.
    assert [one["email"] for one in api.call("GET", f"{base}/members", token=mira)[1]] == [MIRA]
    assert api.call("PATCH", f"{base}/members/{who}", {"role": "owner"}, mira)[0] == 404
    assert api.call("DELETE", f"{base}/members/{who}", token=key)[0] == 404
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    api.post(f"{base}/tickets", 404, mira, title="x", site_id=site, assigned_to=who)
    assert api.call("PUT", f"{base}/alarm-emails", {"email_me": True}, key)[0] == 403
    assert api.call("GET", f"{base}/alarm-settings", token=key)[1]["email_me"] is False
    [operators] = [
        one for one in api.call("GET", f"{base}/roles", token=mira)[1] if one["role"] == "operator"
    ]
    assert operators["members"] == 0


def test_a_key_makes_no_keys_and_no_members(api: Api, mira: str, base: str) -> None:
    api.post(f"{base}/api-keys", 422, mira, name="x", role="owner", days=1)
    everything = api.call("GET", base, token=mira)[1]["permissions"]
    role = api.post(f"{base}/roles", 201, mira, name="Deputy", permissions=everything)
    made = make(api, mira, base, role="own", own_role_id=role["own_role"]["id"])
    assert set(everything) - set(made["permissions"]) == {"integrations.manage", "members.manage"}
    key = made["key"]
    assert api.call("GET", base, token=key)[1]["permissions"] == made["permissions"]
    api.post(f"{base}/api-keys", 403, key, name="x", role="viewer", days=1)
    api.post(f"{base}/invitations", 403, key, email=JONAS, role="viewer")
    assert api.call("GET", f"{base}/roles", token=key)[0] == 403
    # What the role allows changes for the key too. A role that a key has stays.
    url = f"{base}/roles/{role['own_role']['id']}"
    assert api.call("DELETE", url, token=mira)[1]["code"] == "role_in_use"
    assert api.call("PUT", url, {"name": "Deputy", "permissions": []}, mira)[0] == 204
    assert api.call("GET", f"{base}/audit-log", token=key)[0] == 403


def test_nobody_makes_a_key_that_may_more(api: Api, mira: str, base: str) -> None:
    role = api.post(
        f"{base}/roles", 201, mira, name="IT", permissions=["integrations.manage", "tickets.work"]
    )["own_role"]["id"]
    organisation = base.removeprefix("/organisations/")
    jonas = api.join(mira, organisation, JONAS, "own", own_role_id=role)
    refused = api.post(f"{base}/api-keys", 403, jonas, name="x", role="viewer", days=1)
    assert refused["code"] == "more_than_yours"
    # They see which roles there are, but don't change them.
    assert api.call("GET", f"{base}/roles", token=jonas)[0] == 200
    api.post(f"{base}/roles", 403, jonas, name="x", permissions=[])
    make(api, jonas, base, role="own", own_role_id=role)
    # One that got out goes at once, whatever it may do.
    more = make(api, mira, base)
    assert api.call("DELETE", f"{base}/api-keys/{more['id']}", token=jonas)[0] == 204
    assert api.call("GET", base, token=more["key"])[0] == 401


def test_a_key_ends(api: Api, owner: Engine, mira: str, base: str) -> None:
    for days in (0, 367):
        api.post(f"{base}/api-keys", 422, mira, name="x", role="viewer", days=days)
    made = make(api, mira, base)
    url = f"{base}/api-keys/{made['id']}"
    with owner.begin() as db:
        db.execute(text("UPDATE api_keys SET expires_at = now()"))
    assert api.call("GET", base, token=made["key"])[0] == 401
    [listed] = api.call("GET", f"{base}/api-keys", token=mira)[1]
    assert listed["expired"]
    assert api.call("DELETE", url, token=mira)[0] == 204
    assert api.call("DELETE", url, token=mira)[0] == 404
    assert api.call("GET", base, token="cwk_unknown")[0] == 401
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    details = {"name": "Import", "begins": made["begins"]}
    assert [(one["action"], one["details"], one["by_key"]) for one in log[:2]] == [
        ("key.deleted", details, False),
        ("key.added", details, False),
    ]
    with owner.connect() as db:
        kept = db.execute(text("SELECT token_hash FROM api_keys")).all()
        assert kept == []


def test_keys_stay_in_their_organisation(api: Api, mira: str, base: str) -> None:
    made = make(api, mira, base)
    jonas = api.account(JONAS)
    own = f"/organisations/{api.organisation(jonas, 'Other')}"
    assert api.call("GET", f"{own}/api-keys", token=jonas) == (200, [])
    assert api.call("DELETE", f"{own}/api-keys/{made['id']}", token=jonas)[0] == 404
    assert api.call("GET", base, token=made["key"])[0] == 200
