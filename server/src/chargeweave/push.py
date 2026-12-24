"""Messages to the phones of guests, through Firebase Cloud Messaging.

Whoever runs Chargeweave needs a Firebase project of their own for that. Without one nothing is
sent, and the app says the same while it is open. A message gets lost if the server stops right
after it was decided on. That is better than telling somebody twice.
"""

import asyncio
import base64
import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, cast
from urllib.parse import urlencode

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from pydantic import BaseModel, SecretStr

from chargeweave.invoice_pdf import write_money
from chargeweave.models import Payment

log = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
FIREBASE = "https://fcm.googleapis.com"
TIMEOUT = 10
MOST_BYTES = 100_000
# Tokens count for an hour. A new one is fetched somewhat earlier.
LONGEST = 3000
# After that nobody needs to hear it any more, for example if the phone was off.
USEFUL_FOR = "3600s"
# The app makes a channel with this name, whose sound and look the user can change.
CHANNEL = "charging"

# The car should come soon, it never began, it takes nothing any more, it is over.
type News = Literal["plug_in", "not_begun", "full", "over"]
LAST: tuple[News, ...] = ("not_begun", "over")

# Takes address, headers and body. Gives status and body.
type Send = Callable[[str, Mapping[str, str], bytes], tuple[int, bytes]]

TEXTS: dict[str, dict[News, tuple[str, str]]] = {
    "en": {
        "plug_in": ("Plug in soon", "{site} waits for your car only a few more minutes."),
        "not_begun": ("Charging didn't begin", "Nothing was charged at {site}."),
        "full": ("Your car has stopped charging", "It still stands at {site}. {energy} so far."),
        "over": ("Charging is over", "{site}: you paid {amount}."),
    },
    "de": {
        "plug_in": ("Bitte bald einstecken", "{site} wartet nur noch ein paar Minuten."),
        "not_begun": ("Das Laden hat nicht begonnen", "{site}: Es wurde nichts berechnet."),
        "full": ("Ihr Auto lädt nicht mehr", "Es steht noch an {site}. Bis jetzt {energy}."),
        "over": ("Das Laden ist beendet", "{site}: Sie haben {amount} bezahlt."),
    },
}


class Credentials(BaseModel):
    """The part that counts of the file that Firebase gives out for a service account."""

    project_id: str
    client_email: str
    private_key: SecretStr
    token_uri: str


def over_http(address: str, headers: Mapping[str, str], body: bytes) -> tuple[int, bytes]:
    request = urllib.request.Request(address, data=body, headers=dict(headers))  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:  # noqa: S310
            return answer.status, answer.read(MOST_BYTES)
    except urllib.error.HTTPError as error:
        with error:
            return error.code, error.read(MOST_BYTES)


class Phones:
    def __init__(self, credentials: Credentials, send: Send = over_http) -> None:
        self._credentials = credentials
        self._send = send
        key = serialization.load_pem_private_key(
            credentials.private_key.get_secret_value().encode(), password=None
        )
        self._key = cast(rsa.RSAPrivateKey, key)
        self._access: tuple[str, float] | None = None
        self._asking = asyncio.Lock()

    @classmethod
    def from_file(cls, file: str) -> Phones:
        return cls(Credentials.model_validate_json(Path(file).read_bytes()))

    async def tell(self, phone: str, title: str, text: str) -> bool:
        """Returns whether the app is still on that phone. Never raises."""
        try:
            status, answer = await self._post(phone, title, text)
        except (OSError, ValueError, KeyError) as error:
            log.error("a phone was not told: %r", error)
            return True
        if status == 404 and b"UNREGISTERED" in answer:
            return False
        if status != 200:
            log.error("a phone was not told, Firebase answered %s: %r", status, answer[:300])
        return True

    async def _post(self, phone: str, title: str, text: str) -> tuple[int, bytes]:
        message = {
            "token": phone,
            "notification": {"title": title, "body": text},
            "android": {
                "priority": "HIGH",
                "ttl": USEFUL_FOR,
                "notification": {"channel_id": CHANNEL},
            },
        }
        return await asyncio.to_thread(
            self._send,
            f"{FIREBASE}/v1/projects/{self._credentials.project_id}/messages:send",
            {
                "Authorization": f"Bearer {await self._token()}",
                "Content-Type": "application/json",
            },
            json.dumps({"message": message}).encode(),
        )

    async def _token(self) -> str:
        async with self._asking:
            if self._access and time.monotonic() < self._access[1]:
                return self._access[0]
            form = {
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": self._signed(int(time.time())),
            }
            status, answer = await asyncio.to_thread(
                self._send,
                self._credentials.token_uri,
                {"Content-Type": "application/x-www-form-urlencoded"},
                urlencode(form).encode(),
            )
            if status != 200:
                raise ValueError(f"no access to Firebase: {status} {answer[:300]!r}")
            token = str(json.loads(answer)["access_token"])
            self._access = token, time.monotonic() + LONGEST
            return token

    def _signed(self, now: int) -> str:
        """What proves to Google who is asking, as a JSON Web Token."""
        claims = {
            "iss": self._credentials.client_email,
            "scope": SCOPE,
            "aud": self._credentials.token_uri,
            "iat": now,
            "exp": now + 3600,
        }
        parts = [_encoded(json.dumps(part).encode()) for part in ({"alg": "RS256"}, claims)]
        signature = self._key.sign(".".join(parts).encode(), padding.PKCS1v15(), hashes.SHA256())
        return ".".join([*parts, _encoded(signature)])


def _encoded(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def words(payment: Payment, news: News, kwh: float) -> tuple[str, str]:
    lang = payment.language
    title, text = TEXTS[lang][news]
    energy = f"{kwh:.1f}\N{NO-BREAK SPACE}kWh"
    return title, text.format(
        site=payment.site,
        energy=energy.replace(".", ",") if lang == "de" else energy,
        amount=write_money(lang, payment.captured / 100, payment.currency),
    )
