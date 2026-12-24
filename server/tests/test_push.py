"""Telling a guest's phone what becomes of the car."""

import asyncio
import base64
import json
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qs

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import SecretStr

from chargeweave.cashier import Cashier
from chargeweave.database import Sessions
from chargeweave.push import Credentials, Phones

from .test_costs import bill
from .test_guests import Visit
from .test_recorder import Bench, bench

__all__ = ["bench"]

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
CREDENTIALS = Credentials(
    project_id="nordlicht",
    client_email="server@nordlicht.example",
    private_key=SecretStr(
        KEY.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode()
    ),
    token_uri="https://accounts.test/token",
)


class Firebase:
    """What Google's servers would hear."""

    def __init__(self) -> None:
        self.told: list[dict[str, Any]] = []
        self.signed: list[str] = []
        self.answer: tuple[int, bytes] = (200, b"{}")
        self.phones = Phones(CREDENTIALS, self.send)

    def send(self, address: str, headers: Mapping[str, str], body: bytes) -> tuple[int, bytes]:
        if address == CREDENTIALS.token_uri:
            [assertion] = parse_qs(body.decode())["assertion"]
            self.signed.append(assertion)
            return 200, b'{"access_token": "ya29", "expires_in": 3599}'
        assert address == "https://fcm.googleapis.com/v1/projects/nordlicht/messages:send"
        assert headers["Authorization"] == "Bearer ya29"
        self.told.append(json.loads(body)["message"])
        return self.answer

    def texts(self) -> list[str]:
        return [one["notification"]["title"] for one in self.told]


class Trip(Visit):
    def __init__(self, bench: Bench) -> None:
        super().__init__(bench)
        self.firebase = Firebase()
        bench.api._app.state.phones = self.firebase.phones

    def work(self) -> None:
        async def look(sessions: Sessions) -> None:
            await Cashier(sessions, self.desk.stripe, self.firebase.phones).look()

        self.desk.hurry()
        for _ in range(3):
            self.api.in_server(look)

    def listen(self, token: str, phone: str | None = "phone-1") -> int:
        path = f"/guests/payments/{token}/phone"
        return int(self.api.call("PUT", path, {"phone": phone})[0])


@pytest.fixture
def trip(bench: Bench) -> Trip:
    return Trip(bench)


def test_a_phone_hears_when_the_car_is_full_and_when_it_is_over(trip: Trip) -> None:
    token = trip.pay()
    trip.work()
    assert trip.look(token)["can_tell_phone"]
    assert trip.listen(token) == 204
    trip.begin(-60)
    trip.news(-30, 11_000, 1)
    trip.work()
    trip.news(-26, 11_000, 2)
    trip.work()
    # It may only be a pause.
    assert trip.firebase.told == []
    trip.news(-20, 11_000, 3)
    trip.work()
    trip.work()
    [full] = trip.firebase.told
    assert full["token"] == "phone-1"
    assert full["notification"] == {
        "title": "Ihr Auto lädt nicht mehr",
        "body": "Es steht noch an Harbour. Bis jetzt 10,0\u00a0kWh.",
    }
    trip.news(-19, 11_000, 4, ended=True)
    bill(trip.bench)
    trip.work()
    trip.work()
    over = trip.firebase.told[1]["notification"]
    assert over["title"] == "Das Laden ist beendet"
    assert over["body"].startswith("Harbour: Sie haben ")
    assert len(trip.firebase.told) == 2
    # Nothing more to say, so the phone is forgotten, and nobody can put it back.
    assert trip.ask("SELECT phone FROM payments") is None
    assert not trip.look(token)["can_tell_phone"]
    assert trip.listen(token) == 409


def test_a_car_that_charges_again_after_a_pause(trip: Trip) -> None:
    token = trip.pay()
    trip.work()
    trip.listen(token)
    trip.begin(-60)
    # A car that waits before it charges isn't full.
    trip.news(-40, 1000, 1)
    trip.work()
    trip.news(-20, 8_000, 2)
    trip.work()
    assert trip.firebase.told == []


def test_a_phone_hears_that_time_is_running_out(trip: Trip) -> None:
    token = trip.pay()
    trip.work()
    trip.listen(token)
    trip.work()
    assert trip.firebase.told == []
    trip.do("UPDATE payments SET reserved_at = now() - interval '8 minutes'")
    trip.work()
    trip.do("UPDATE payments SET reserved_at = now() - interval '11 minutes'")
    trip.work()
    trip.work()
    assert trip.firebase.texts() == ["Bitte bald einstecken", "Das Laden hat nicht begonnen"]


def test_an_app_that_was_removed(trip: Trip) -> None:
    token = trip.pay()
    trip.work()
    trip.listen(token)
    trip.firebase.answer = 404, b'{"error": {"details": [{"errorCode": "UNREGISTERED"}]}}'
    trip.do("UPDATE payments SET reserved_at = now() - interval '8 minutes'")
    trip.work()
    assert trip.ask("SELECT phone FROM payments") is None


def test_firebase_does_not_hold_up_the_money(trip: Trip) -> None:
    token = trip.pay()
    trip.work()
    trip.listen(token)

    def broken(*_: Any) -> tuple[int, bytes]:
        raise OSError("no route")

    trip.firebase.phones = Phones(CREDENTIALS, broken)
    trip.do("UPDATE payments SET reserved_at = now() - interval '11 minutes'")
    trip.work()
    trip.work()
    assert trip.step(token) == "not_charged"


def test_who_does_not_want_to_hear_it(trip: Trip) -> None:
    token = trip.pay()
    trip.work()
    trip.listen(token)
    assert trip.listen(token, None) == 204
    trip.do("UPDATE payments SET reserved_at = now() - interval '8 minutes'")
    trip.work()
    assert trip.firebase.told == []
    assert trip.listen(token, "with\nlines") == 422
    trip.api._app.state.phones = None
    assert not trip.look(token)["can_tell_phone"]
    assert trip.listen(token) == 409


def test_google_can_check_who_asks() -> None:
    firebase = Firebase()

    async def twice() -> None:
        await firebase.phones.tell("a", "Title", "Text")
        await firebase.phones.tell("b", "Title", "Text")

    asyncio.run(twice())
    # One proof does for both messages.
    [assertion] = firebase.signed
    head, claims, signature = assertion.split(".")

    def decoded(part: str) -> bytes:
        return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))

    KEY.public_key().verify(
        decoded(signature), f"{head}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256()
    )
    assert json.loads(decoded(head)) == {"alg": "RS256"}
    found = json.loads(decoded(claims))
    assert found["iss"] == CREDENTIALS.client_email
    assert found["aud"] == CREDENTIALS.token_uri
    assert found["exp"] - found["iat"] == 3600
