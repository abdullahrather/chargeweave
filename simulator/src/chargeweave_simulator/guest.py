"""Drivers without a card: they scan the code on the station and pay with a card of their bank.

They do what a phone would do, and only with the stand-in for Stripe. On Stripe's own page someone
has to type a card number.
"""

import asyncio
import json
import logging
import random
import urllib.error
import urllib.request
from urllib.parse import urlsplit

log = logging.getLogger(__name__)


class _Stay(urllib.request.HTTPRedirectHandler):
    """After paying, the browser would be sent to the website, which may not be running."""

    def redirect_request(self, *_: object) -> None:
        return None


_open = urllib.request.build_opener(_Stay).open


class Phones:
    def __init__(self, url: str) -> None:
        self._url = url.rstrip("/")

    async def pay(self, code: str, evse: int) -> bool:
        """Has the amount reserved. The server has the station start after that."""
        try:
            return await asyncio.to_thread(self._pay, code, evse)
        except OSError as error:  # urllib's own errors, too
            # Such as a station that has no connection just then.
            log.warning("a guest couldn't pay: %s", error)
            if isinstance(error, urllib.error.HTTPError):
                error.close()
            return False

    def _pay(self, code: str, evse: int) -> bool:
        # Each guest has a phone of their own, and the server lets none of them pay too often.
        phone = f"10.{random.randrange(256)}.{random.randrange(256)}.{random.randrange(1, 255)}"  # noqa: S311
        request = urllib.request.Request(  # noqa: S310  # the address is the user's own
            f"{self._url}/guests/points/{code}/{evse}/payments",
            json.dumps({"language": random.choice(("de", "de", "en"))}).encode(),  # noqa: S311
            {"Content-Type": "application/json", "X-Forwarded-For": phone},
        )
        with _open(request, timeout=30) as response:
            page = str(json.load(response)["url"])
        if not urlsplit(page).path.startswith("/pay/"):
            log.error("The server uses Stripe itself, so simulated guests can't pay.")
            return False
        try:
            with _open(page, b"card=works", timeout=30):
                return False  # the page was shown again
        except urllib.error.HTTPError as error:
            with error:
                return error.code == 303 and "declined" not in error.headers["Location"]
