"""Signing in without a password."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave import background, passkeys

from .authenticator import PRESENT, Authenticator
from .conftest import Api

MIRA = "mira@example.com"


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


def add(api: Api, token: str, phone: Authenticator, want: int = 201, name: str = "Phone") -> Any:
    options = api.post("/me/passkey-options", 200, token)["options"]
    return api.post("/me/passkeys", want, token, name=name, credential=phone.make(options))


def options(api: Api) -> Any:
    return api.post("/auth/passkey-options", 200)["options"]


def sign_in(api: Api, phone: Authenticator, want: int = 200) -> Any:
    return api.post("/auth/passkey", want, credential=phone.sign(options(api)))


def long_ago(owner: Engine) -> None:
    with owner.begin() as db:
        db.execute(text("UPDATE sessions SET confirmed_at = now() - interval '11 minutes'"))


def test_a_passkey_signs_in_without_an_address(api: Api, mira: str) -> None:
    phone = Authenticator()
    added = add(api, mira, phone)
    assert (added["name"], added["last_used_at"]) == ("Phone", None)
    mail = api.outbox.sent[-1]
    assert (mail.to, mail.subject) == (MIRA, "Passkey added")
    assert "http://web.test/en/account" in mail.body

    signed_in = sign_in(api, phone)
    assert signed_in["user"]["email"] == MIRA
    assert api.call("GET", "/me", token=signed_in["token"]) == (200, signed_in["user"])
    [listed] = api.call("GET", "/me/passkeys", token=mira)[1]
    assert (listed["id"], listed["last_used_at"] is not None) == (added["id"], True)

    assert api.call("DELETE", f"/me/passkeys/{added['id']}", token=mira)[0] == 204
    assert api.outbox.sent[-1].subject == "Passkey deleted"
    assert sign_in(api, phone, 401)["code"] == "unknown_passkey"
    # What it was signed in to goes on.
    assert api.me(signed_in["token"]) == 200


def test_what_the_browser_is_asked(api: Api, mira: str) -> None:
    phone = Authenticator()
    add(api, mira, phone)
    asked = api.post("/me/passkey-options", 200, mira)["options"]
    assert asked["rp"] == {"name": "Chargeweave", "id": "web.test"}
    assert asked["user"]["name"] == MIRA
    chosen = asked["authenticatorSelection"]
    assert (chosen["residentKey"], chosen["userVerification"]) == ("required", "required")
    assert len(asked["excludeCredentials"]) == 1
    # Whoever signs in isn't told which passkeys there are.
    asked = options(api)
    assert (asked["allowCredentials"], asked["userVerification"]) == ([], "required")


def test_an_answer_is_good_once(api: Api, mira: str, owner: Engine) -> None:
    phone = Authenticator()
    made = phone.make(api.post("/me/passkey-options", 200, mira)["options"])
    api.post("/me/passkeys", 201, mira, name="Phone", credential=made)
    api.post("/me/passkeys", 400, mira, name="Phone", credential=made)

    signed = phone.sign(options(api))
    api.post("/auth/passkey", 200, credential=signed)
    api.post("/auth/passkey", 401, credential=signed)

    late = phone.sign(options(api))
    with owner.begin() as db:
        db.execute(text("UPDATE passkey_challenges SET expires_at = now()"))
    api.post("/auth/passkey", 401, credential=late)
    api.in_server(background.clean_up)
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM passkey_challenges")) == 0
    # One that we never asked.
    invented = options(api) | {"challenge": "bm90LW91cnM"}
    api.post("/auth/passkey", 401, credential=phone.sign(invented))
    # Asked for something else.
    other = phone.sign(api.post("/me/confirm-options", 200, mira)["options"])
    api.post("/auth/passkey", 401, credential=other)


@pytest.mark.parametrize(
    "wrong",
    [
        {"origin": "https://web.test.evil.example"},
        {"origin": "http://web.test:8080"},
        {"website": "evil.example"},
        {"flags": PRESENT},
        {"count": 0},
    ],
)
def test_a_passkey_only_works_here_and_for_its_owner(
    api: Api, mira: str, wrong: dict[str, Any]
) -> None:
    phone = Authenticator()
    add(api, mira, phone)
    sign_in(api, phone)
    for name, value in wrong.items():
        setattr(phone, name, value)
    assert sign_in(api, phone, 401)["code"] == "unknown_passkey"

    another = Authenticator()
    for name, value in wrong.items():
        setattr(another, name, value)
    if "count" not in wrong:
        assert add(api, mira, another, 400)["code"] == "invalid_passkey"


def test_a_signature_by_another_key(api: Api, mira: str) -> None:
    phone, copy = Authenticator(), Authenticator()
    add(api, mira, phone)
    copy.id, copy.user, copy.count = phone.id, phone.user, 100
    sign_in(api, copy, 401)
    # Neither can anybody take over the id of someone else's.
    jonas = api.account("jonas@example.com")
    add(api, jonas, copy, 400)
    assert sign_in(api, phone)["user"]["email"] == MIRA
    # A passkey that says it belongs to somebody else is wrong.
    phone.user = copy.user
    sign_in(api, phone, 401)


@pytest.mark.parametrize(
    "broken",
    [
        {},
        {"response": None},
        {"rawId": "x", "response": {"clientDataJSON": "bnVsbA"}},
        {"rawId": 1, "response": {"clientDataJSON": 1}},
        {"rawId": "x", "response": {"clientDataJSON": "eyJjaGFsbGVuZ2UiOiAiX3c9PSJ9"}},
    ],
)
def test_nonsense_is_refused(api: Api, mira: str, broken: dict[str, Any]) -> None:
    api.post("/auth/passkey", 401, credential=broken)
    api.post("/me/passkeys", 400, mira, name="x", credential=broken)
    phone = Authenticator()
    add(api, mira, phone)
    signed = phone.sign(options(api))
    signed["response"] |= {"authenticatorData": "x", "signature": None}
    api.post("/auth/passkey", 401, credential=signed)
    signed = phone.sign(options(api))
    signed["response"]["userHandle"] = "x"
    api.post("/auth/passkey", 401, credential=signed)


def test_changing_the_way_in_needs_a_recent_proof(api: Api, mira: str, owner: Engine) -> None:
    phone = Authenticator()
    passkey = add(api, mira, phone)["id"]
    options = api.post("/me/passkey-options", 200, mira)["options"]
    long_ago(owner)

    def refused() -> None:
        answer = api.post("/me/passkey-options", 403, mira)
        assert answer["code"] == "confirm_first"
        made = Authenticator().make(options)
        api.post("/me/passkeys", 403, mira, name="x", credential=made)
        assert api.call("DELETE", f"/me/passkeys/{passkey}", token=mira)[0] == 403

    refused()
    api.post("/me/confirm", 403, mira, password="wrong password")
    api.post("/me/confirm", 422, mira)
    refused()
    # Reading needs none.
    assert len(api.call("GET", "/me/passkeys", token=mira)[1]) == 1

    api.post("/me/confirm", 204, mira, password="long enough pw")
    api.post("/me/passkey-options", 200, mira)
    long_ago(owner)
    asked = api.post("/me/confirm-options", 200, mira)["options"]
    assert len(asked["allowCredentials"]) == 1
    api.post("/me/confirm", 204, mira, credential=phone.sign(asked))
    assert api.call("DELETE", f"/me/passkeys/{passkey}", token=mira)[0] == 204


def test_nobody_confirms_with_the_passkey_of_another(api: Api, mira: str, owner: Engine) -> None:
    jonas = api.account("jonas@example.com")
    phone = Authenticator()
    passkey = add(api, mira, phone)["id"]
    assert api.call("GET", "/me/passkeys", token=jonas) == (200, [])
    assert api.call("DELETE", f"/me/passkeys/{passkey}", token=jonas)[0] == 404
    long_ago(owner)
    asked = api.post("/me/confirm-options", 200, jonas)["options"]
    api.post("/me/confirm", 403, jonas, credential=phone.sign(asked))
    # Only this session, not the others of the same person.
    other = api.sign_in(MIRA)
    long_ago(owner)
    api.post("/me/confirm", 204, mira, password="long enough pw")
    api.post("/me/passkey-options", 403, other)


def test_not_too_many(api: Api, mira: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(passkeys, "MOST", 2)
    add(api, mira, Authenticator())
    add(api, mira, Authenticator())
    assert add(api, mira, Authenticator(), 409)["code"] == "too_many_passkeys"


def test_an_api_key_has_no_passkeys(api: Api, mira: str) -> None:
    base = f"/organisations/{api.organisation(mira)}"
    key = api.post(f"{base}/api-keys", 201, mira, name="x", role="viewer", days=1)["key"]
    assert api.call("GET", "/me/passkeys", token=key)[0] == 401
    api.post("/me/passkey-options", 401, key)
