"""Requests to servers whose addresses people type in, such as those of roaming partners.

Nothing here may be talked into asking a server inside our own network: only HTTPS, only addresses
that everybody can reach, and no redirects. The name is looked up once, and the connection goes to
the address that was checked, so that a name can't point somewhere else a moment later.
"""

import asyncio
import contextlib
import http.client
import ipaddress
import socket
import ssl
from collections.abc import Mapping
from concurrent.futures import Executor
from urllib.parse import urlsplit

TIMEOUT = 10
# For all of an answer. A slow server must not keep us waiting byte by byte.
PATIENCE = 30
MOST_BYTES = 5_000_000


class NotAsked(Exception):
    """We don't ask at such an address."""


class TooLong(Exception):
    """The answer is."""


class _Line:
    """The connection of one request, so that it can be cut while a thread waits for an answer."""

    def __init__(self) -> None:
        self._sock: socket.socket | None = None
        self._cut = False

    def take(self, sock: socket.socket) -> None:
        self._sock = sock
        if self._cut:
            sock.close()

    def cut(self) -> None:
        self._cut = True
        if self._sock:
            with contextlib.suppress(OSError):  # it is closed already
                # Not the one of an SSL socket, which would change what the thread is using.
                socket.socket.shutdown(self._sock, socket.SHUT_RDWR)


async def request(
    method: str,
    url: str,
    content: bytes | None,
    headers: Mapping[str, str],
    *,
    private: bool = False,
    threads: Executor | None = None,
) -> tuple[int, bytes]:
    """The status and the body. With `private`, servers on this machine or network may be asked
    too, also without TLS. OSError and HTTPException if there is no answer."""
    line = _Line()
    try:
        async with asyncio.timeout(PATIENCE):
            return await asyncio.get_running_loop().run_in_executor(
                threads, _send, line, method, url, content, headers, private
            )
    finally:
        line.cut()


def _send(
    line: _Line,
    method: str,
    url: str,
    content: bytes | None,
    headers: Mapping[str, str],
    private: bool,
) -> tuple[int, bytes]:
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError as error:
        raise NotAsked("not an address") from error
    if (
        not host
        or parts.username
        or parts.scheme not in ({"https", "http"} if private else {"https"})
    ):
        raise NotAsked("only https:// addresses")
    secure = parts.scheme == "https"
    port = port or (443 if secure else 80)
    connection = http.client.HTTPConnection(host, port, timeout=TIMEOUT)
    connection.sock = _connect(host, port, private)
    try:
        line.take(connection.sock)
        if secure:
            context = ssl.create_default_context()
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            wrapped = context.wrap_socket(
                connection.sock, server_hostname=host, do_handshake_on_connect=False
            )
            connection.sock = wrapped
            line.take(wrapped)
            wrapped.do_handshake()
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        connection.request(method, path, content, dict(headers))
        answer = connection.getresponse()
        found = answer.read(MOST_BYTES + 1)
        if len(found) > MOST_BYTES:
            raise TooLong("the answer is too long")
        return answer.status, found
    finally:
        connection.close()


def _connect(host: str, port: int, private: bool) -> socket.socket:
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except UnicodeError as error:  # letters that no name can have, or too many of them
        raise NotAsked("not an address that a server can have") from error
    addresses = [str(one[4][0]) for one in found]
    # One bad address among good ones is reason enough not to trust the name.
    if not private and not all(_is_public(address) for address in addresses):
        raise NotAsked("only addresses that everybody can reach")
    # A name can have an IPv6 address that can't be reached from here, next to one that can.
    for address in addresses[:-1]:
        with contextlib.suppress(OSError):
            return socket.create_connection((address, port), timeout=TIMEOUT)
    return socket.create_connection((addresses[-1], port), timeout=TIMEOUT)


# The only addresses of IPv6 that are given out for the internet.
_GIVEN_OUT = ipaddress.ip_network("2000::/3")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.partition("%")[0])
    if isinstance(ip, ipaddress.IPv6Address):
        # Ways to write an IPv4 address as an IPv6 one.
        inner = ip.ipv4_mapped or ip.sixtofour or (ip.teredo[1] if ip.teredo else None)
        if inner is None and ip in _NAT64:
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is not None and not inner.is_global:
            return False
        # Python also calls some global that only mean something inside a network, such as fec0::1.
        if inner is None and ip not in _GIVEN_OUT:
            return False
    return ip.is_global and not ip.is_multicast
