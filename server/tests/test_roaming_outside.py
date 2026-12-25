"""Asking the servers of partners, and none of our own."""

import asyncio
import base64
import itertools
import json
import socket
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from chargeweave import internet
from chargeweave.roaming.outside import PartnerError, Refused, partners_over_http


class Partner(ThreadingHTTPServer):
    answer: tuple[int, bytes, dict[str, str]] = (200, b"", {})
    asked: list[tuple[str, str, str | None, bytes]]
    numbers: list[tuple[str | None, str | None]]


class Handler(BaseHTTPRequestHandler):
    server: Partner

    def _answer(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        asked = (self.command, self.path, self.headers.get("Authorization"), body)
        self.server.asked.append(asked)
        numbers = (self.headers.get("X-Request-ID"), self.headers.get("X-Correlation-ID"))
        self.server.numbers.append(numbers)
        status, content, headers = self.server.answer
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    do_GET = do_POST = _answer

    def log_message(self, format: str, *args: Any) -> None:
        pass


@pytest.fixture
def partner() -> Iterator[Partner]:
    with Partner(("127.0.0.1", 0), Handler) as server:
        server.asked, server.numbers = [], []
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        yield server
        server.shutdown()
        thread.join()


def ask(url: str, method: str = "GET", body: Any = None, *, private: bool = True) -> Any:
    return asyncio.run(partners_over_http(private=private)(method, url, "the-token", body))


def url_of(partner: Partner, path: str = "/versions?a=b") -> str:
    return f"http://127.0.0.1:{partner.server_port}{path}"


def test_the_data_of_an_answer(partner: Partner) -> None:
    partner.answer = (200, json.dumps({"status_code": 1000, "data": [1, 2]}).encode(), {})
    assert ask(url_of(partner)) == [1, 2]
    assert ask(url_of(partner), "POST", {"token": "x"}) == [1, 2]
    token = f"Token {base64.b64encode(b'the-token').decode()}"
    assert partner.asked == [
        ("GET", "/versions?a=b", token, b""),
        ("POST", "/versions?a=b", token, b'{"token": "x"}'),
    ]


def test_the_next_address_if_one_cannot_be_reached(
    partner: Partner, monkeypatch: pytest.MonkeyPatch
) -> None:
    look_up = socket.getaddrinfo

    def find(host: str, *args: Any, **named: Any) -> Any:
        if host != "partner.example":
            return look_up(host, *args, **named)
        kind = (socket.AF_INET, socket.SOCK_STREAM, 6, "")
        return [(*kind, (ip, partner.server_port)) for ip in ("127.0.0.2", "127.0.0.1")]

    monkeypatch.setattr(socket, "getaddrinfo", find)
    partner.answer = (200, b'{"status_code": 1000, "data": "here"}', {})
    assert ask(f"http://partner.example:{partner.server_port}/versions") == "here"


@pytest.mark.parametrize(
    ("status", "content", "said"),
    [
        (200, b"<html>", "no JSON"),
        (200, b"[]", "not an OCPI answer"),
        (200, b'{"status_code": 2001, "status_message": "No role"}', "2001: No role"),
        (401, b'{"status_code": 1000}', "refused with 401"),
        (302, b"", "no JSON"),
        (404, b"<html>", "refused with 404"),
    ],
)
def test_an_answer_that_is_none(partner: Partner, status: int, content: bytes, said: str) -> None:
    partner.answer = (status, content, {"Location": url_of(partner, "/elsewhere")})
    with pytest.raises(PartnerError, match=said):
        ask(url_of(partner))
    # A redirect isn't followed.
    assert len(partner.asked) == 1


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",  # noqa: S104  # nobody listens here
        "::1",
        "fd00::1",
        "::ffff:127.0.0.1",
        "64:ff9b::7f00:1",
        "2002:7f00:1::",
        "::7f00:1",
        "fec0::1",
    ],
)
def test_no_server_of_our_own_is_asked(monkeypatch: pytest.MonkeyPatch, address: str) -> None:
    def find(*_: Any, **__: Any) -> Any:
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in ("8.8.8.8", address)
        ]

    def connect(*_: Any, **__: Any) -> Any:
        raise AssertionError("it was asked")

    monkeypatch.setattr(socket, "getaddrinfo", find)
    monkeypatch.setattr(socket, "create_connection", connect)
    with pytest.raises(PartnerError, match="everybody can reach"):
        ask("https://partner.example/versions", private=False)


@pytest.mark.parametrize(
    "url",
    [
        "http://partner.example",
        "file:///etc/passwd",
        "https://",
        "https://a:b@c.example",
        "https://[x",
        "https://\x9d.example",
        f"https://{'a' * 70}.example",
    ],
)
def test_only_https(url: str) -> None:
    with pytest.raises(PartnerError, match="address"):
        ask(url, private=False)


@pytest.mark.parametrize(
    ("status", "content", "refused"),
    [
        (404, b"<html>", True),
        (400, b'{"status_code": 2001}', True),
        (200, b'{"status_code": 2003}', True),
        (200, b'{"status_code": 3000}', False),
        (401, b'{"status_code": 2000}', False),
        (429, b"", False),
        (502, b"", False),
    ],
)
def test_what_is_wrong_with_the_question_and_what_with_the_server(
    partner: Partner, status: int, content: bytes, refused: bool
) -> None:
    partner.answer = (status, content, {})
    with pytest.raises(PartnerError) as error:
        ask(url_of(partner))
    assert isinstance(error.value, Refused) == refused


def test_every_request_has_its_numbers(partner: Partner) -> None:
    partner.answer = (200, b'{"status_code": 1000}', {})
    for _ in range(2):
        ask(url_of(partner))
    one, two = partner.numbers
    assert len({*one, *two}) == 4


def test_a_slow_answer_is_cut_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(internet, "PATIENCE", 0.5)
    ended = threading.Event()

    def drip(server: socket.socket) -> None:
        line, _ = server.accept()
        try:
            with line:
                for byte in itertools.cycle(b"HTTP/1.1 200 OK\r\nX: "):
                    line.sendall(bytes([byte]))
                    time.sleep(0.02)
        except OSError:  # nobody listens any more
            ended.set()

    with socket.create_server(("127.0.0.1", 0)) as server:
        threading.Thread(target=drip, args=[server], daemon=True).start()
        began = time.monotonic()
        with pytest.raises(PartnerError, match="can't be reached"):
            ask(f"http://127.0.0.1:{server.getsockname()[1]}/versions")
        assert ended.wait(3)
        # The thread that listened is free again too, or the loop would still wait for it.
        assert time.monotonic() - began < 5
