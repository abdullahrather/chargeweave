"""Requests to the servers of roaming partners."""

import base64
import http.client
import json
from collections.abc import Mapping
from typing import Any, Protocol
from uuid import uuid4

from chargeweave.internet import NotAsked, TooLong, request

NONE: Mapping[str, str] = {}


class PartnerError(Exception):
    """The partner's server couldn't be asked, or its answer isn't one."""


class Refused(PartnerError):
    """The partner is there, but doesn't want this, or doesn't know what it is about."""


class Ask(Protocol):
    async def __call__(
        self, method: str, url: str, token: str, body: Any, headers: Mapping[str, str] = ...
    ) -> Any:
        """Gives what is in "data"."""


def numbered(headers: Mapping[str, str]) -> dict[str, str]:
    """OCPI wants both on every request, so that both sides find it in their logs."""
    return {**headers, "X-Request-ID": str(uuid4()), "X-Correlation-ID": str(uuid4())}


def partners_over_http(*, private: bool = False) -> Ask:
    """With `private`, servers on this machine or network may be asked too, also without TLS."""

    async def ask(
        method: str, url: str, token: str, body: Any, headers: Mapping[str, str] = NONE
    ) -> Any:
        encoded = base64.b64encode(token.encode()).decode()
        shown = {
            **numbered(headers),
            "Authorization": f"Token {encoded}",
            "Accept": "application/json",
        }
        content = None
        if body is not None:
            content = json.dumps(body).encode()
            shown["Content-Type"] = "application/json"
        try:
            status, answer = await request(method, url, content, shown, private=private)
        except (NotAsked, TooLong) as error:
            raise PartnerError(str(error)) from error
        except (OSError, http.client.HTTPException) as error:  # a timeout is an OSError as well
            raise PartnerError(f"can't be reached: {error!r}") from error
        return _data_of(status, answer)

    return ask


def _data_of(status: int, content: bytes) -> Any:
    # The others say that something is wrong between us, not with what was sent.
    if 400 <= status < 500 and status not in (401, 403, 408, 429):
        raise Refused(f"refused with {status}: {content[:200].decode(errors='replace')}")
    try:
        answer = json.loads(content)
    except ValueError as error:
        raise PartnerError(f"no JSON, status {status}") from error
    if not isinstance(answer, dict) or not isinstance(answer.get("status_code"), int):
        raise PartnerError(f"not an OCPI answer, status {status}")
    if not (200 <= status < 300 and 1000 <= answer["status_code"] < 2000):
        said = str(answer.get("status_message") or "")[:200]
        kind = Refused if status < 300 and 2000 <= answer["status_code"] < 3000 else PartnerError
        raise kind(f"refused with {status}, {answer['status_code']}: {said}")
    return answer.get("data")
