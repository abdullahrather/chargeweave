import re
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from chargeweave import accounts
from chargeweave.background import clean_up
from chargeweave.rate_limits import Limit

from .conftest import Api

MIRA = "mira@example.com"
PASSWORD = "long enough pw"


def test_sign_up_confirm_and_sign_in(api: Api) -> None:
    api.post(
        "/auth/sign-up",
        202,
        email="  Mira@Example.com ",
        password=PASSWORD,
        name=" Mira ",
        locale="de",
    )
    refused = api.post("/auth/sign-in", 403, email=MIRA, password=PASSWORD)
    assert refused["code"] == "email_not_verified"

    [mail] = api.outbox.sent
    assert (mail.to, mail.subject) == (MIRA, "Bestätigen Sie Ihre E-Mail-Adresse")
    assert "http://web.test/de/verify-email?token=" in mail.body
    link = api.outbox.last_token(MIRA)
    api.post("/auth/verify-email", 204, token=link)
    # A link works once.
    assert api.post("/auth/verify-email", 400, token=link)["code"] == "invalid_token"

    signed_in = api.post("/auth/sign-in", 200, email="MIRA@example.com", password=PASSWORD)
    status, me = api.call("GET", "/me", token=signed_in["token"])
    assert status == 200
    assert me == signed_in["user"]
    assert (me["email"], me["name"], me["locale"]) == (MIRA, "Mira", "de")

    api.post("/auth/sign-out", 204, auth=signed_in["token"])
    assert api.me(signed_in["token"]) == 401


def test_sign_up_tells_nobody_whether_an_account_exists(api: Api) -> None:
    token = api.account(MIRA)
    api.sign_up(MIRA, "another password")

    assert api.outbox.sent[-1].subject == "You already have a Chargeweave account"
    # Nothing about the account has changed.
    assert api.me(token) == 200
    api.post("/auth/sign-in", 401, email=MIRA, password="another password")
    api.sign_in(MIRA)


def test_other_answers_are_the_same_without_an_account(api: Api) -> None:
    api.account(MIRA)
    sent = len(api.outbox.sent)
    for path in ("/auth/forgot-password", "/auth/resend-verification"):
        api.post(path, 202, email="nobody@example.com")
    # A confirmed address needs no new confirmation link.
    api.post("/auth/resend-verification", 202, email=MIRA)
    assert len(api.outbox.sent) == sent

    unknown = api.post("/auth/sign-in", 401, email="nobody@example.com", password=PASSWORD)
    wrong = api.post("/auth/sign-in", 401, email=MIRA, password="wrong password")
    assert unknown == wrong


def test_says_what_is_wrong_with_each_field(api: Api) -> None:
    answer = api.post(
        "/auth/sign-up", 422, email="not-an-address", password="short", name=" ", locale="fr"
    )
    assert answer["code"] == "invalid"
    assert answer["fields"] == {
        "email": "invalid",
        "password": "too_short",
        "name": "required",
        "locale": "invalid",
    }
    answer = api.post(
        "/auth/sign-up", 422, email=MIRA, password="x" * 129, name="a\x00b", locale="en"
    )
    assert answer["fields"] == {"password": "too_long", "name": "invalid"}
    assert api.post("/auth/sign-in", 422)["fields"] == {"email": "required", "password": "required"}
    assert not api.outbox.sent


def test_an_expired_link_does_not_work(api: Api, owner: Engine) -> None:
    api.sign_up(MIRA)
    expired = api.outbox.last_token(MIRA)
    with owner.begin() as db:
        db.execute(text("UPDATE email_tokens SET expires_at = now()"))
    api.post("/auth/verify-email", 400, token=expired)
    api.post("/auth/resend-verification", 202, email=MIRA)
    api.post("/auth/verify-email", 204, token=api.outbox.last_token(MIRA))


def test_asking_for_a_new_link_does_not_break_the_last_one(api: Api) -> None:
    api.account(MIRA)
    api.post("/auth/forgot-password", 202, email=MIRA)
    first = api.outbox.last_token(MIRA)
    api.post("/auth/forgot-password", 202, email=MIRA)
    second = api.outbox.last_token(MIRA)
    api.post("/auth/reset-password", 204, token=first, password=PASSWORD)
    # Using one link ends the others.
    api.post("/auth/reset-password", 400, token=second, password=PASSWORD)


def test_a_new_password_signs_out_every_device(api: Api) -> None:
    phone, laptop = api.account(MIRA), api.sign_in(MIRA)
    api.post("/auth/forgot-password", 202, email=MIRA)
    link = api.outbox.last_token(MIRA)

    # A password link is not a confirmation link.
    api.post("/auth/verify-email", 400, token=link)
    api.post("/auth/reset-password", 422, token=link, password="short")
    api.post("/auth/reset-password", 204, token=link, password="a brand new one")
    api.post("/auth/reset-password", 400, token=link, password="and another one")

    assert (api.me(phone), api.me(laptop)) == (401, 401)
    api.post("/auth/sign-in", 401, email=MIRA, password=PASSWORD)
    api.sign_in(MIRA, "a brand new one")


def test_resetting_the_password_confirms_the_address(api: Api) -> None:
    api.sign_up(MIRA)
    api.post("/auth/forgot-password", 202, email=MIRA)
    api.post(
        "/auth/reset-password",
        204,
        token=api.outbox.last_token(MIRA),
        password=PASSWORD,
    )
    api.sign_in(MIRA)


def test_a_sign_in_that_overlaps_a_password_change_fails(
    api: Api, owner: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    api.account(MIRA)

    async def changed_meanwhile(password_hash: str | None, _: str) -> bool:
        with owner.begin() as db:
            db.execute(text("UPDATE users SET password_hash = 'new'"))
        return True

    monkeypatch.setattr(accounts, "password_matches", changed_meanwhile)
    api.post("/auth/sign-in", 401, email=MIRA, password=PASSWORD)


def test_an_expired_session_ends(api: Api, owner: Engine) -> None:
    token = api.account(MIRA)
    with owner.begin() as db:
        db.execute(text("UPDATE sessions SET expires_at = now()"))
    assert api.me(token) == 401


def test_guessing_a_password_is_slowed_down(api: Api) -> None:
    api.account(MIRA)  # signs in once
    for _ in range(9):
        api.post("/auth/sign-in", 401, email=MIRA, password="wrong password")
    answer = api.post("/auth/sign-in", 429, email=MIRA, password=PASSWORD)
    assert answer["code"] == "rate_limited"


def test_emails_to_one_address_are_limited_per_network(api: Api) -> None:
    api.sign_up(MIRA)
    for _ in range(4):
        api.post("/auth/forgot-password", 202, email=MIRA)
    for path in ("/auth/forgot-password", "/auth/resend-verification"):
        api.post(path, 429, email=MIRA)
    # Signing up again must look the same as always, but sends nothing more.
    for _ in range(20):
        api.sign_up(MIRA)
    assert len(api.outbox.sent) == 5

    # Someone who used up their tries has not locked out the owner of the address.
    api.come_from("203.0.113.7")
    api.post("/auth/forgot-password", 202, email=MIRA)
    assert len(api.outbox.sent) == 6


def test_many_networks_can_not_flood_an_inbox(api: Api) -> None:
    api.account(MIRA)
    for n in range(19):
        api.come_from(f"203.0.113.{n}")
        api.post("/auth/forgot-password", 202, email=MIRA)
    api.come_from("198.51.100.1")
    api.post("/auth/forgot-password", 429, email=MIRA)


def test_tries_are_limited_per_network_address(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(accounts, "ACCOUNT_LIMIT", Limit("account", 3, timedelta(minutes=15)))
    for n in range(3):
        api.post("/auth/sign-in", 401, email=f"{n}@example.com", password="a common password")
    for path, body in {
        "/auth/sign-up": {"email": MIRA, "password": PASSWORD, "name": "Mira", "locale": "en"},
        "/auth/verify-email": {"token": "x"},
        "/auth/resend-verification": {"email": MIRA},
        "/auth/sign-in": {"email": MIRA, "password": PASSWORD},
        "/auth/forgot-password": {"email": MIRA},
        "/auth/reset-password": {"token": "x", "password": PASSWORD},
    }.items():
        api.post(path, 429, **body)


def test_a_new_time_window_starts_from_zero(api: Api, owner: Engine) -> None:
    for _ in range(10):
        api.post("/auth/sign-in", 401, email=MIRA, password=PASSWORD)
    api.post("/auth/sign-in", 429, email=MIRA, password=PASSWORD)
    with owner.begin() as db:
        db.execute(text("UPDATE rate_limits SET window_ends_at = now()"))
    api.post("/auth/sign-in", 401, email=MIRA, password=PASSWORD)


PUBLIC = {
    "getHealth",
    "signUp",
    "verifyEmail",
    "resendVerification",
    "signIn",
    "askForPasskey",
    "signInWithPasskey",
    "startSso",
    "finishSso",
    "takeSamlAnswer",
    "forgotPassword",
    "resetPassword",
    # Anyone may look for a place to charge.
    "findGuestSites",
    "getGuestSite",
    # Guests know a code or a token.
    "getGuestPoint",
    "payAsGuest",
    "getGuestPayment",
    "stopAsGuest",
    "getGuestInvoice",
    "emailGuestInvoices",
    "tellGuestPhone",
    "getLogo",
}


# What meters and batteries say, with keys of their own.
REPORTS = {
    "measureBuilding": {"amps": [1, 2, 3]},
    "reportBattery": {"percent": 50, "watts": 0},
}


def test_everything_else_needs_a_sign_in(api: Api) -> None:
    contract = api.contract()
    checked = 0
    for path, methods in contract["paths"].items():
        for method, operation in methods.items():
            if operation["operationId"] not in PUBLIC:
                # Such a key is looked up together with saving what it says.
                body = REPORTS.get(operation["operationId"])
                for token in ("", "unknown"):
                    url = re.sub(r"{\w+}", str(uuid4()), path)
                    status, answer = api.call(method.upper(), url, body, token)
                    assert (status, answer["code"]) == (401, "unauthenticated"), path
                checked += 1
    assert checked


def test_cleaning_up_deletes_only_what_has_expired(api: Api, owner: Engine) -> None:
    kept = api.account(MIRA)
    ended = api.sign_in(MIRA)
    api.post("/auth/forgot-password", 202, email=MIRA)
    with owner.begin() as db:
        newest = "(SELECT max(created_at) FROM sessions)"
        db.execute(text(f"UPDATE sessions SET expires_at = now() WHERE created_at = {newest}"))
        db.execute(text("UPDATE email_tokens SET expires_at = now()"))
        db.execute(text("UPDATE rate_limits SET window_ends_at = now()"))
    api.in_server(clean_up)
    with owner.connect() as db:
        left = [
            db.scalar(text(f"SELECT count(*) FROM {table}"))
            for table in ("sessions", "email_tokens", "rate_limits")
        ]
    assert left == [1, 0, 0]
    assert (api.me(kept), api.me(ended)) == (200, 401)
