"""Signing in with the accounts of one's organisation."""

import time
from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave import background, oidc

from .conftest import Api
from .identity_provider import EC, OTHER_RSA, RSA, IdentityProvider

MIRA = "mira@nordlicht.example"
LENA = "lena@nordlicht.example"
JONAS = "jonas@nordlicht.example"


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> IdentityProvider:
    one = IdentityProvider()
    monkeypatch.setattr(oidc, "request", one.request)
    return one


@pytest.fixture
def records(api: Api) -> dict[str, list[str]]:
    """What the DNS says."""
    known: dict[str, list[str]] = {}

    async def look_up(name: str) -> list[str]:
        return known.get(name, [])

    api._app.state.look_up = look_up
    return known


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira)}"


@pytest.fixture
def sso(
    api: Api, mira: str, base: str, records: dict[str, list[str]], provider: IdentityProvider
) -> str:
    """An organisation where it is set up, and new people become viewers."""
    prove(api, mira, base, records)
    connect(api, mira, base, provider)
    return base


def prove(
    api: Api,
    token: str,
    base: str,
    records: dict[str, list[str]],
    domain: str = "nordlicht.example",
) -> str:
    added = api.post(f"{base}/sso/domains", 201, token, domain=domain)
    records.setdefault(added["record_name"], []).append(added["record_text"])
    api.post(f"{base}/sso/domains/{added['id']}/check", 204, token)
    return str(added["id"])


def connect(
    api: Api, token: str, base: str, provider: IdentityProvider, want: int = 204, **more: Any
) -> Any:
    body = {
        "kind": "oidc",
        "issuer": provider.issuer,
        "client_id": "chargeweave",
        "client_secret": provider.secret,
        "new_people": {"role": "viewer"},
    } | more
    status, answer = api.call("PUT", f"{base}/sso/provider", body, token)
    assert status == want, answer
    return answer


def require(api: Api, token: str, base: str, want: int = 204, required: bool = True) -> Any:
    status, answer = api.call("PUT", f"{base}/sso/required", {"required": required}, token)
    assert status == want, answer
    return answer


def start(api: Api, email: str = LENA, want: int = 200) -> Any:
    return api.post("/auth/sso", want, email=email, locale="de")


def finish(api: Api, started: Any, back: dict[str, str], want: int = 200) -> Any:
    browser = started["browser_token"]
    return api.post("/auth/sso/finish", want, browser_token=browser, **back)


def sign_in(api: Api, provider: IdentityProvider, email: str = LENA, want: int = 200) -> Any:
    started = start(api, email)
    return finish(api, started, provider.visit(started["url"]), want)


def members(api: Api, token: str, base: str) -> dict[str, str]:
    found = api.call("GET", f"{base}/members", token=token)[1]
    return {one["email"]: one["role"] for one in found}


def settings(api: Api, token: str, base: str) -> Any:
    status, answer = api.call("GET", f"{base}/sso", token=token)
    assert status == 200, answer
    return answer


def test_somebody_new_signs_in(
    api: Api, sso: str, mira: str, provider: IdentityProvider, owner: Engine
) -> None:
    assert settings(api, mira, sso)["provider"]["worked_at"] is None
    signed_in = sign_in(api, provider, f" {LENA.upper()} ")
    assert (signed_in["user"]["email"], signed_in["user"]["name"]) == (LENA, "Lena Brandt")
    assert signed_in["user"]["locale"] == "de"
    lena = signed_in["token"]
    assert api.call("GET", sso, token=lena)[1]["role"] == "viewer"
    assert settings(api, mira, sso)["provider"]["worked_at"]
    with owner.connect() as db:
        hours = db.scalar(
            text(
                "SELECT round(extract(epoch FROM expires_at - now()) / 3600) FROM sessions"
                " WHERE sso_organisation_id IS NOT NULL"
            )
        )
    assert hours == 12
    log = api.call("GET", f"{sso}/audit-log", token=mira)[1]
    joined = {"email": LENA, "role": "viewer"}
    assert (log[0]["action"], log[0]["details"]) == ("member.joined", joined)

    # The same person, also when the address is another one by now.
    provider.claims["email"] = "lena.neu@nordlicht.example"
    assert sign_in(api, provider)["user"]["email"] == LENA
    assert len(members(api, mira, sso)) == 2


def test_without_a_role_only_the_invited_get_in(
    api: Api, sso: str, mira: str, provider: IdentityProvider, owner: Engine
) -> None:
    connect(api, mira, sso, provider, new_people=None)
    log = api.call("GET", f"{sso}/audit-log", token=mira)[1]
    assert [entry["details"].get("role") for entry in log[:2]] == ["none", "viewer"]
    assert sign_in(api, provider, want=403)["code"] == "sso_not_member"
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM users")) == 1
    api.post(f"{sso}/invitations", 202, mira, email=LENA, role="operator")
    lena = sign_in(api, provider)["token"]
    assert api.call("GET", sso, token=lena)[1]["role"] == "operator"
    assert api.call("GET", f"{sso}/invitations", token=mira)[1] == []


def test_a_member_keeps_role_and_password(
    api: Api, sso: str, mira: str, provider: IdentityProvider
) -> None:
    api.join(mira, sso.split("/")[-1], LENA, "technician")
    lena = sign_in(api, provider)["token"]
    assert api.call("GET", sso, token=lena)[1]["role"] == "technician"
    api.sign_in(LENA)


def test_an_account_that_somebody_else_prepared(
    api: Api, sso: str, provider: IdentityProvider, owner: Engine
) -> None:
    """They signed up with the address of somebody else, and wait for its owner to confirm it."""
    api.sign_up(LENA, "known to the thief")
    link = api.outbox.last_token(LENA)
    signed_in = sign_in(api, provider)
    assert signed_in["user"]["name"] == "Lena Brandt"
    api.post("/auth/sign-in", 401, email=LENA, password="known to the thief")
    api.post("/auth/verify-email", 400, token=link)


def test_an_address_that_somebody_else_has_now(
    api: Api, sso: str, provider: IdentityProvider
) -> None:
    sign_in(api, provider)
    provider.claims["sub"] = "person-2"
    assert sign_in(api, provider, want=409)["code"] == "sso_other_person"


def test_the_provider_is_only_believed_for_the_domains(
    api: Api, sso: str, provider: IdentityProvider
) -> None:
    api.account("ceo@other.example")
    for claims in (
        {"email": "ceo@other.example"},
        {"email": "lena@sub.nordlicht.example"},
        {"email": "lena@nordlicht.example@other.example"},
        {"email": None},
        {"email": 5},
        {"email_verified": False},
        {"email_verified": "false"},
    ):
        provider.claims = claims
        assert sign_in(api, provider, want=403)["code"] == "sso_wrong_address", claims


@pytest.mark.parametrize(
    "claims",
    [
        {"iss": "https://login.example/other"},
        {"aud": "another program"},
        {"aud": ["chargeweave", "another program"]},
        {"azp": "another program"},
        {"nonce": "of another sign-in"},
        {"nonce": None},
        {"exp": 1_700_000_000},
        {"exp": None},
        {"iat": None},
        {"iat": 4_000_000_000},
        {"sub": None},
        {"sub": ""},
        {"sub": "x" * 256},
    ],
)
def test_a_token_that_is_not_for_this(
    api: Api, sso: str, provider: IdentityProvider, claims: dict[str, Any]
) -> None:
    provider.claims = claims
    assert sign_in(api, provider, want=400)["code"] == "sso_failed"


def test_a_token_for_several_programs(api: Api, sso: str, provider: IdentityProvider) -> None:
    provider.claims = {"aud": ["chargeweave", "another program"], "azp": "chargeweave"}
    sign_in(api, provider)


def test_who_signed_the_token(api: Api, sso: str, provider: IdentityProvider) -> None:
    provider.key = OTHER_RSA
    assert sign_in(api, provider, want=400)["code"] == "sso_failed"
    provider.key, provider.headers = RSA, {"kid": "unknown"}
    sign_in(api, provider, want=400)
    # Signed with what others can know, too.
    for key, algorithm in ((provider.secret.ljust(32), "HS256"), (None, "none")):
        provider.key, provider.algorithm, provider.headers = key, algorithm, {"kid": "one"}
        sign_in(api, provider, want=400)
    # A key that is there for something else.
    provider.key, provider.algorithm = RSA, "RS256"
    provider.keys[0]["use"] = "enc"
    sign_in(api, provider, want=400)

    provider.key, provider.algorithm, provider.headers = EC, "ES256", {"kid": "two"}
    sign_in(api, provider)
    # Some don't say which key it is.
    provider.keys[0]["use"] = "sig"
    provider.headers = {}
    sign_in(api, provider)


def test_only_the_browser_that_went_there_comes_back(
    api: Api, sso: str, provider: IdentityProvider, owner: Engine
) -> None:
    started, other = start(api), start(api)
    back = provider.visit(started["url"])
    finish(api, other, back, 400)
    api.post("/auth/sso/finish", 400, browser_token="x", state="nonsense", code="x")
    finish(api, started, back)
    # Once.
    finish(api, started, back, 400)
    back = provider.visit(other["url"])
    with owner.begin() as db:
        db.execute(text("UPDATE sso_sign_ins SET expires_at = now()"))
    finish(api, other, back, 400)
    api.in_server(background.clean_up)
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM sso_sign_ins")) == 0


def test_the_app_signs_in(api: Api, sso: str, provider: IdentityProvider) -> None:
    started = api.post("/auth/sso", 200, email=LENA, locale="en", app=True)
    back = provider.visit(started["url"])
    # That is how the website knows where to lead the browser.
    assert back["state"].endswith(".app")
    assert not provider.visit(start(api)["url"])["state"].endswith(".app")
    # Not changed on the way.
    finish(api, started, back | {"state": back["state"].removesuffix(".app")}, 400)
    finish(api, started, back)


def test_a_provider_that_fails(api: Api, sso: str, provider: IdentityProvider) -> None:
    started = start(api)
    back = provider.visit(started["url"])
    provider.down = True
    assert start(api, want=503)["code"] == "sso_unreachable"
    assert finish(api, started, back, 503)["code"] == "sso_unreachable"
    provider.down = False
    provider.secret = "another one now"
    assert sign_in(api, provider, want=503)["code"] == "sso_unreachable"


def test_a_provider_that_wants_the_secret_in_the_form(
    api: Api, sso: str, provider: IdentityProvider
) -> None:
    provider.discovery["token_endpoint_auth_methods_supported"] = ["client_secret_post"]
    sign_in(api, provider)


def test_addresses_without_it(
    api: Api, mira: str, base: str, provider: IdentityProvider, records: dict[str, list[str]]
) -> None:
    connect(api, mira, base, provider)
    # The domain isn't proven yet.
    added = api.post(f"{base}/sso/domains", 201, mira, domain="nordlicht.example")
    assert start(api, want=404)["code"] == "sso_unknown"
    records[added["record_name"]] = [added["record_text"]]
    api.post(f"{base}/sso/domains/{added['id']}/check", 204, mira)
    start(api)
    start(api, "lena@other.example", 404)
    assert api.call("DELETE", f"{base}/sso/domains/{added['id']}", token=mira)[0] == 204
    start(api, want=404)


def test_a_domain_is_proven_with_the_dns(
    api: Api, mira: str, base: str, records: dict[str, list[str]]
) -> None:
    added = api.post(f"{base}/sso/domains", 201, mira, domain=" Bücher.Example. ")
    assert added["domain"] == "xn--bcher-kva.example"
    assert added["record_name"] == "_chargeweave.xn--bcher-kva.example"
    check = f"{base}/sso/domains/{added['id']}/check"
    assert api.post(check, 409, mira)["code"] == "not_proven"
    records[added["record_name"]] = ["v=spf1 -all", "chargeweave-proof=of-somebody-else"]
    api.post(check, 409, mira)
    records[added["record_name"]].append(added["record_text"])
    api.post(check, 204, mira)
    api.post(check, 204, mira)
    assert settings(api, mira, base)["domains"][0]["proven_at"]
    again = api.post(f"{base}/sso/domains", 409, mira, domain="xn--bcher-kva.example")
    assert again["code"] == "domain_known"
    for wrong in ("example", "a b.example", "mira@nordlicht.example", "-a.example", "a..example"):
        api.post(f"{base}/sso/domains", 422, mira, domain=wrong)

    async def down(name: str) -> list[str]:
        raise OSError

    other = api.post(f"{base}/sso/domains", 201, mira, domain="other.example")["id"]
    api._app.state.look_up = down
    unreachable = api.post(f"{base}/sso/domains/{other}/check", 503, mira)
    assert unreachable["code"] == "dns_unreachable"


def test_a_domain_belongs_to_one_organisation(
    api: Api, mira: str, base: str, records: dict[str, list[str]]
) -> None:
    prove(api, mira, base, records)
    theirs = f"/organisations/{api.organisation(mira, 'Theirs')}"
    # Others may say it, but not whether anybody has it, before they have shown it.
    added = api.post(f"{theirs}/sso/domains", 201, mira, domain="nordlicht.example")
    check = f"{theirs}/sso/domains/{added['id']}/check"
    assert api.post(check, 409, mira)["code"] == "not_proven"
    records[added["record_name"]].append(added["record_text"])
    assert api.post(check, 409, mira)["code"] == "domain_taken"


def test_only_owners_set_it_up(api: Api, sso: str, mira: str, provider: IdentityProvider) -> None:
    permissions = ["organisation.manage", "members.manage", "integrations.manage"]
    role = api.post(f"{sso}/roles", 201, mira, name="Office", permissions=permissions)["own_role"]
    jonas = api.join(mira, sso.split("/")[-1], JONAS, "own", own_role_id=role["id"])
    provider.asked = []
    connect(api, jonas, sso, provider, 403)
    assert provider.asked == []
    require(api, jonas, sso, 403, required=False)
    assert api.call("GET", f"{sso}/sso", token=jonas)[0] == 403


def test_the_provider_is_asked_before_it_is_kept(
    api: Api, mira: str, base: str, provider: IdentityProvider
) -> None:
    for wrong in (
        {"issuer": "https://login.example/other"},
        {"token_endpoint": None},
        {"jwks_uri": "http://login.example/keys"},
        {"authorization_endpoint": "javascript:alert(1)"},
    ):
        provider.discovery = wrong
        assert connect(api, mira, base, provider, 409)["code"] == "provider_unusable", wrong
    provider.discovery = {}
    for issuer in (
        "login.example",
        "ftp://login.example",
        "https://a:b@login.example",
        "https://x/?a",
    ):
        connect(api, mira, base, provider, 422, issuer=issuer)
    connect(api, mira, base, provider, 422, new_people={"role": "owner"})
    # With a slash that the provider doesn't write.
    connect(api, mira, base, provider, issuer=f"{provider.issuer}/")
    assert settings(api, mira, base)["provider"]["issuer"] == provider.issuer


def test_the_secret_goes_to_nobody_else(
    api: Api, sso: str, mira: str, provider: IdentityProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert provider.secret not in str(settings(api, mira, sso))
    # Without it, only the role changes.
    connect(api, mira, sso, provider, client_secret=None, new_people={"role": "operator"})
    lena = sign_in(api, provider)["token"]
    assert api.call("GET", sso, token=lena)[1]["role"] == "operator"
    # Mira goes on.
    mira = sign_in_as(api, provider, MIRA, "person-m")

    other = IdentityProvider("https://other.example")
    monkeypatch.setattr(oidc, "request", other.request)
    refused = connect(api, mira, sso, other, 409, client_secret=None)
    assert refused["code"] == "secret_needed"
    assert connect(api, mira, sso, provider, 409)["code"] == "provider_unusable"
    connect(api, mira, sso, other)
    # Whoever came from the old one is signed out, except who did this.
    assert (api.me(lena), api.me(mira)) == (401, 200)
    assert settings(api, mira, sso)["provider"]["worked_at"] is None
    other.claims["sub"] = "the new one calls her that"
    assert sign_in(api, other)["user"]["email"] == LENA


def sign_in_as(api: Api, provider: IdentityProvider, email: str, subject: str) -> str:
    provider.claims["sub"] = subject
    token = str(sign_in(api, provider, email)["token"])
    del provider.claims["sub"]
    return token


def test_only_with_single_sign_on(
    api: Api, sso: str, mira: str, provider: IdentityProvider
) -> None:
    jonas = api.join(mira, sso.split("/")[-1], JONAS, "operator")
    api.join(mira, sso.split("/")[-1], "extern@other.example", "viewer")
    key = api.post(f"{sso}/api-keys", 201, mira, name="Import", role="viewer", days=1)["key"]
    assert require(api, mira, sso, 409)["code"] == "sso_not_tried"
    sign_in(api, provider)
    require(api, mira, sso)
    found = settings(api, mira, sso)
    assert (found["required"], found["left_out"]) == (True, ["extern@other.example"])

    refused = api.call("GET", f"{sso}/sites", token=jonas)
    assert (refused[0], refused[1]["code"]) == (403, "sso_required")
    [listed] = api.call("GET", "/organisations", token=jonas)[1]
    assert listed["needs_sso"] is True
    with_sso = sign_in_as(api, provider, JONAS, "person-j")
    assert api.call("GET", f"{sso}/sites", token=with_sso)[0] == 200
    [listed] = api.call("GET", "/organisations", token=with_sso)[1]
    assert listed["needs_sso"] is False
    # Owners have a way back, and programs have no browser.
    assert api.call("GET", f"{sso}/sites", token=mira)[0] == 200
    assert api.call("GET", f"{sso}/sites", token=key)[0] == 200
    # That of another organisation isn't good here.
    theirs = f"/organisations/{api.organisation(mira, 'Theirs')}"
    assert api.call("GET", theirs, token=with_sso)[0] == 404

    require(api, mira, sso, required=False)
    assert api.call("GET", f"{sso}/sites", token=jonas)[0] == 200
    require(api, mira, sso)
    # Without a provider everybody would be shut out.
    assert api.call("DELETE", f"{sso}/sso/provider", token=mira)[0] == 204
    assert settings(api, mira, sso)["required"] is False
    assert api.me(with_sso) == 401
    assert api.call("GET", f"{sso}/sites", token=jonas)[0] == 200


def test_single_sign_on_of_another_organisation_does_not_count(
    api: Api, sso: str, mira: str, provider: IdentityProvider, owner: Engine
) -> None:
    lena = sign_in(api, provider)["token"]
    theirs = api.organisation(mira, "Theirs")
    api.post(f"/organisations/{theirs}/invitations", 202, mira, email=LENA, role="viewer")
    api.post("/invitations/accept", 200, lena, token=api.outbox.last_token(LENA))
    assert api.call("GET", f"/organisations/{theirs}", token=lena)[0] == 200
    with owner.begin() as db:
        db.execute(
            text("UPDATE organisations SET sso_required = true WHERE id = :id"), {"id": theirs}
        )
    refused = api.call("GET", f"/organisations/{theirs}", token=lena)
    assert (refused[0], refused[1]["code"]) == (403, "sso_required")


def test_who_is_removed_is_signed_out(
    api: Api, sso: str, mira: str, provider: IdentityProvider
) -> None:
    lena = sign_in(api, provider)
    connect(api, mira, sso, provider, new_people=None)
    path = f"{sso}/members/{lena['user']['id']}"
    assert api.call("DELETE", path, token=mira)[0] == 204
    assert api.me(lena["token"]) == 401
    assert sign_in(api, provider, want=403)["code"] == "sso_not_member"


def test_a_role_of_their_own_for_new_people(
    api: Api, sso: str, mira: str, provider: IdentityProvider
) -> None:
    role = api.post(f"{sso}/roles", 201, mira, name="Night shift", permissions=[])["own_role"]
    own = {"role": "own", "own_role_id": role["id"]}
    connect(api, mira, sso, provider, new_people=own)
    assert settings(api, mira, sso)["provider"]["new_people"] == {"role": "own", "own_role": role}
    in_use = api.call("DELETE", f"{sso}/roles/{role['id']}", token=mira)
    assert (in_use[0], in_use[1]["code"]) == (409, "role_in_use")
    lena = sign_in(api, provider)["token"]
    assert api.call("GET", sso, token=lena)[1]["own_role"] == role


def test_a_name_that_is_none(api: Api, sso: str, provider: IdentityProvider) -> None:
    provider.claims = {"name": "A\x00\nB" + "x" * 200, "sub": "a"}
    assert sign_in(api, provider, "a@nordlicht.example")["user"]["name"] == "A  B" + "x" * 96
    provider.claims = {"name": None, "sub": "b"}
    assert sign_in(api, provider, "b@nordlicht.example")["user"]["name"] == "b"


def test_clocks_may_differ_a_little(api: Api, sso: str, provider: IdentityProvider) -> None:
    now = int(time.time())
    provider.claims = {"iat": now + 30, "exp": now - 30}
    sign_in(api, provider)
