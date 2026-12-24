from typing import Any

import pytest
from sqlalchemy import Engine, text

from .conftest import Api

MIRA, JONAS, LENA = "mira@example.com", "jonas@example.com", "lena@example.com"


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    """The address of an organisation that Mira owns."""
    return f"/organisations/{api.organisation(mira)}"


def make(api: Api, token: str, base: str, name: str, *permissions: str) -> str:
    return str(
        api.post(f"{base}/roles", 201, token, name=name, permissions=list(permissions))["own_role"][
            "id"
        ]
    )


def join(api: Api, owner: str, base: str, email: str, role_id: str) -> str:
    organisation = base.removeprefix("/organisations/")
    return api.join(owner, organisation, email, "own", own_role_id=role_id)


def members(api: Api, token: str, base: str) -> dict[str, dict[str, Any]]:
    return {one["email"]: one for one in api.call("GET", f"{base}/members", token=token)[1]}


def refused(answer: tuple[int, Any]) -> str:
    assert answer[0] in (403, 409), answer
    return str(answer[1]["code"])


def test_a_role_of_its_own_allows_what_is_in_it(api: Api, mira: str, base: str) -> None:
    prices = make(api, mira, base, " Pricing ", "prices.manage")
    *usual, role = api.call("GET", f"{base}/roles", token=mira)[1]
    assert [(one["role"], one["members"]) for one in usual] == [
        ("owner", 1),
        ("operator", 0),
        ("technician", 0),
        ("viewer", 0),
    ]
    # Whoever sets prices has to see them.
    assert role == {
        "role": "own",
        "own_role": {"id": prices, "name": "Pricing"},
        "permissions": ["business.see", "prices.manage"],
        "members": 0,
    }

    jonas = join(api, mira, base, JONAS, prices)
    [mine] = api.call("GET", "/organisations", token=jonas)[1]
    assert (mine["role"], mine["own_role"]) == ("own", {"id": prices, "name": "Pricing"})
    assert mine["permissions"] == ["business.see", "prices.manage"]
    assert api.call("GET", base, token=jonas) == (200, mine)
    assert members(api, jonas, base)[JONAS]["own_role"]["name"] == "Pricing"
    assert api.call("GET", f"{base}/roles", token=mira)[1][-1]["members"] == 1

    tariff = {"currency": "EUR", "tax_percent": 19, "parts": [{"kind": "energy", "price": 0.5}]}
    api.post(f"{base}/price-lists", 201, jonas, name="Everyone", prices=tariff)
    api.post(f"{base}/sites", 403, jonas, name="Harbour", address="Kiel")
    assert api.call("GET", f"{base}/roles", token=jonas)[0] == 403

    # A change counts at once, for everybody who has it.
    change = {"name": "Building", "permissions": ["network.manage"]}
    assert api.call("PUT", f"{base}/roles/{prices}", change, mira)[0] == 204
    api.post(f"{base}/sites", 201, jonas, name="Harbour", address="Kiel")
    assert api.call("GET", f"{base}/price-lists", token=jonas)[0] == 403


def test_nobody_gives_out_more_than_they_have(api: Api, mira: str, base: str) -> None:
    office = make(api, mira, base, "Office", "members.manage", "tickets.work")
    prices = make(api, mira, base, "Pricing", "prices.manage")
    everything = make(
        api, mira, base, "Deputy", "members.manage", "prices.manage", "network.manage"
    )
    jonas = join(api, mira, base, JONAS, office)
    lena = join(api, mira, base, LENA, prices)
    ids = {email: one["user_id"] for email, one in members(api, mira, base).items()}
    more = "more_than_yours"

    def ask(method: str, path: str, body: Any = None, token: str = jonas) -> tuple[int, Any]:
        return api.call(method, f"{base}/{path}", body, token)

    # To themselves, to others, by a role, by changing one.
    for role in (
        {"role": "owner"},
        {"role": "viewer"},
        {"role": "own", "own_role_id": everything},
    ):
        assert refused(ask("PATCH", f"members/{ids[JONAS]}", role)) == more
        assert refused(ask("POST", "invitations", {"email": "new@example.com"} | role)) == more
    wanted = {"name": "Mine", "permissions": ["audit.see"]}
    assert refused(ask("POST", "roles", wanted)) == more
    assert refused(ask("PUT", f"roles/{office}", wanted)) == more
    # Nor do they take it from those who have more.
    assert refused(ask("PUT", f"roles/{prices}", {"name": "None", "permissions": []})) == more
    assert refused(ask("DELETE", f"roles/{everything}")) == more
    for who in (MIRA, LENA):
        assert refused(ask("PATCH", f"members/{ids[who]}", {"role": "own", "own_role_id": office}))
        assert refused(ask("DELETE", f"members/{ids[who]}")) == more
    api.post(f"{base}/invitations", 202, mira, email="chief@example.com", role="owner")
    [chief] = ask("GET", "invitations")[1]
    assert refused(ask("DELETE", f"invitations/{chief['id']}")) == more
    again = {"email": "chief@example.com", "role": "own", "own_role_id": office}
    assert refused(ask("POST", "invitations", again)) == more
    assert members(api, lena, base)[JONAS]["own_role"]["id"] == office

    # What is within their own is theirs to do.
    field = make(api, jonas, base, "Field", "tickets.work")
    assert ask("PUT", f"roles/{field}", {"name": "Yard", "permissions": []})[0] == 204
    api.post(
        f"{base}/invitations", 202, jonas, email="new@example.com", role="own", own_role_id=field
    )
    assert ask("PATCH", f"members/{ids[JONAS]}", {"role": "own", "own_role_id": field})[0] == 204
    assert ask("GET", "roles")[0] == 403


def test_all_permissions_do_not_make_an_owner(api: Api, mira: str, base: str) -> None:
    everything = api.call("GET", base, token=mira)[1]["permissions"]
    deputy = make(api, mira, base, "Deputy", *everything)
    jonas = join(api, mira, base, JONAS, deputy)
    ids = {email: one["user_id"] for email, one in members(api, mira, base).items()}
    assert api.call("GET", base, token=jonas)[1]["permissions"] == everything
    themselves = f"{base}/members/{ids[JONAS]}"
    assert refused(api.call("PATCH", themselves, {"role": "owner"}, jonas)) == "more_than_yours"
    assert refused(api.call("DELETE", f"{base}/members/{ids[MIRA]}", token=jonas))
    # They aren't one of the owners that there has to be.
    me = f"{base}/members/{ids[MIRA]}"
    change = {"role": "own", "own_role_id": deputy}
    assert refused(api.call("PATCH", me, change, mira)) == "last_owner"
    assert refused(api.call("DELETE", me, token=mira)) == "last_owner"


def test_a_role_in_use_stays(api: Api, owner: Engine, mira: str, base: str) -> None:
    role = make(api, mira, base, "Night shift", "tickets.work")
    url = f"{base}/roles/{role}"
    invited = {"email": JONAS, "role": "own", "own_role_id": role}
    api.post(f"{base}/invitations", 202, mira, **invited)
    [pending] = api.call("GET", f"{base}/invitations", token=mira)[1]
    assert (pending["own_role"], pending["permissions"]) == (
        {"id": role, "name": "Night shift"},
        ["tickets.work"],
    )
    assert refused(api.call("DELETE", url, token=mira)) == "role_in_use"
    # An invitation that nobody can accept any more doesn't count.
    with owner.begin() as db:
        db.execute(text("UPDATE invitations SET expires_at = now()"))
    assert api.call("DELETE", url, token=mira)[0] == 204
    assert api.call("DELETE", url, token=mira)[0] == 404
    api.post(f"{base}/invitations", 404, mira, **invited)

    role = make(api, mira, base, "Night shift", "tickets.work")
    jonas = join(api, mira, base, JONAS, role)
    assert refused(api.call("DELETE", f"{base}/roles/{role}", token=mira)) == "role_in_use"
    me = members(api, mira, base)[JONAS]["user_id"]
    assert api.call("DELETE", f"{base}/members/{me}", token=jonas)[0] == 204
    assert api.call("DELETE", f"{base}/roles/{role}", token=mira)[0] == 204


def test_names_and_fields_are_checked(api: Api, mira: str, base: str) -> None:
    role = make(api, mira, base, "Night shift")
    other = make(api, mira, base, "Day shift")
    api.post(f"{base}/roles", 409, mira, name="night SHIFT", permissions=[])
    same = {"name": "Night shift", "permissions": []}
    assert refused(api.call("PUT", f"{base}/roles/{other}", same, mira)) == "role_known"
    assert api.call("PUT", f"{base}/roles/{role}", same, mira)[0] == 204
    api.post(f"{base}/roles", 422, mira, name="x", permissions=["everything"])
    api.post(f"{base}/invitations", 422, mira, email=JONAS, role="own")
    api.post(f"{base}/invitations", 422, mira, email=JONAS, role="viewer", own_role_id=role)


def test_roles_stay_in_their_organisation(api: Api, mira: str, base: str) -> None:
    theirs = make(api, mira, base, "Night shift")
    jonas = api.account(JONAS)
    own = f"/organisations/{api.organisation(jonas, 'Other')}"
    assert all(one["role"] != "own" for one in api.call("GET", f"{own}/roles", token=jonas)[1])
    api.post(f"{own}/invitations", 404, jonas, email=LENA, role="own", own_role_id=theirs)
    assert api.call("DELETE", f"{own}/roles/{theirs}", token=jonas)[0] == 404


def test_work_goes_to_those_who_may_do_it(api: Api, mira: str, base: str) -> None:
    for email, name, permission in (
        (JONAS, "Field", "tickets.work"),
        (LENA, "Pricing", "prices.manage"),
    ):
        join(api, mira, base, email, make(api, mira, base, name, permission))
    ids = {email: one["user_id"] for email, one in members(api, mira, base).items()}
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
    work = {"title": "Cable is torn", "site_id": site}
    api.post(f"{base}/tickets", 201, mira, **work, assigned_to=ids[JONAS])
    api.post(f"{base}/tickets", 404, mira, **work, assigned_to=ids[LENA])


def test_the_audit_log_names_the_role(api: Api, mira: str, base: str) -> None:
    # Even one that is called like one of the usual ones.
    role = make(api, mira, base, "owner", "tickets.work")
    join(api, mira, base, JONAS, role)
    jonas = members(api, mira, base)[JONAS]["user_id"]
    api.call("PATCH", f"{base}/members/{jonas}", {"role": "viewer"}, mira)
    change = {"name": "Yard", "permissions": ["network.manage", "tickets.work"]}
    api.call("PUT", f"{base}/roles/{role}", change, mira)
    api.call("DELETE", f"{base}/roles/{role}", token=mira)
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert [(entry["action"], entry["details"]) for entry in log[:-1]] == [
        ("role.deleted", {"name": "Yard"}),
        (
            "role.changed",
            {"name": "Yard", "before": "tickets.work", "after": "network.manage, tickets.work"},
        ),
        ("role.renamed", {"before": "owner", "after": "Yard"}),
        (
            "member.role_changed",
            {"email": JONAS, "before": "own", "own_before": "owner", "after": "viewer"},
        ),
        ("member.joined", {"email": JONAS, "role": "own", "own_role": "owner"}),
        ("member.invited", {"email": JONAS, "role": "own", "own_role": "owner"}),
        ("role.added", {"name": "owner", "permissions": "tickets.work"}),
    ]
