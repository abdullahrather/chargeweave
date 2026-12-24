"""Requests to the servers of roaming partners.

Their addresses come from people and from the partners themselves. So nothing here may be talked
into asking a server inside our own network: only HTTPS, only addresses that everybody can reach,
and no redirects. The name is looked up once, and the connection goes to the address that was
checked, so that a name can't point somewhere else a moment later.
"""

import asyncio
import base64
import contextlib
import http.client
import ipaddress
import json
import socket
import ssl
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.parse import urlsplit
from uuid import uuid4

NONE: Mapping[str, str] = {}
TIMEOUT = 10
# For all of an answer. A slow server must not keep us waiting byte by byte.
PATIENCE = 30
MOST_BYTES = 5_000_000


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
        try:
            async with asyncio.timeout(PATIENCE):
                status, content = await asyncio.to_thread(
                    _send, method, url, token, body, numbered(headers), private
                )
        except (OSError, http.client.HTTPException) as error:  # a timeout is an OSError as well
            raise PartnerError(f"can't be reached: {error!r}") from error
        return _data_of(status, content)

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


def _send(
    method: str, url: str, token: str, body: Any, more: dict[str, str], private: bool
) -> tuple[int, bytes]:
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError as error:
        raise PartnerError("not an address") from error
    if (
        not host
        or parts.username
        or parts.scheme not in ({"https", "http"} if private else {"https"})
    ):
        raise PartnerError("only https:// addresses")
    secure = parts.scheme == "https"
    port = port or (443 if secure else 80)
    connection = http.client.HTTPConnection(host, port, timeout=TIMEOUT)
    connection.sock = _connect(host, port, private)
    try:
        if secure:
            context = ssl.create_default_context()
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            connection.sock = context.wrap_socket(connection.sock, server_hostname=host)
        encoded = base64.b64encode(token.encode()).decode()
        headers = {**more, "Authorization": f"Token {encoded}", "Accept": "application/json"}
        content = None
        if body is not None:
            content = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        connection.request(method, path, content, headers)
        answer = connection.getresponse()
        found = answer.read(MOST_BYTES + 1)
        if len(found) > MOST_BYTES:
            raise PartnerError("the answer is too long")
        return answer.status, found
    finally:
        connection.close()


def _connect(host: str, port: int, private: bool) -> socket.socket:
    addresses = [
        str(found[4][0]) for found in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ]
    # One bad address among good ones is reason enough not to trust the name.
    if not private and not all(_is_public(address) for address in addresses):
        raise PartnerError("only addresses that everybody can reach")
    # A name can have an IPv6 address that can't be reached from here, next to one that can.
    for address in addresses[:-1]:
        with contextlib.suppress(OSError):
            return socket.create_connection((address, port), timeout=TIMEOUT)
    return socket.create_connection((addresses[-1], port), timeout=TIMEOUT)


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.partition("%")[0])
    if isinstance(ip, ipaddress.IPv6Address):
        # Ways to write an IPv4 address as an IPv6 one.
        inner = ip.ipv4_mapped or ip.sixtofour or (ip.teredo[1] if ip.teredo else None)
        if inner is None and ip in ipaddress.ip_network("64:ff9b::/96"):
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is not None and not inner.is_global:
            return False
    return ip.is_global and not ip.is_multicast
