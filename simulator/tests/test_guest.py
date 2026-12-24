"""Drivers without a card: what they do to pay, and what a station makes of it."""

import asyncio
import json
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from chargeweave_simulator.car import Car
from chargeweave_simulator.check import compare_payment
from chargeweave_simulator.city import KINDS
from chargeweave_simulator.guest import Phones
from chargeweave_simulator.station import Settings, Station, Visit
from chargeweave_simulator.v16 import Talk16

from .server import Server, running


class Desk:
    """Chargeweave and the stand-in for Stripe, as far as a phone sees them."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, bytes]] = []
        self.phones: list[str] = []
        self.status = 201
        self.page = "/pay/cs_test_1"
        self.location = "http://nowhere.invalid/thank-you"
        desk = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                desk.asked.append((self.path, body))
                if self.path.startswith("/pay/"):
                    self.send_response(303)
                    self.send_header("Location", desk.location)
                    self.end_headers()
                    return
                desk.phones.append(self.headers["X-Forwarded-For"])
                self.send_response(desk.status)
                self.end_headers()
                self.wfile.write(json.dumps({"url": desk.url + desk.page}).encode())

            def log_message(self, *_: Any) -> None: ...

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def desk() -> Iterator[Desk]:
    desk = Desk()
    thread = threading.Thread(target=desk.server.serve_forever)
    thread.start()
    yield desk
    desk.server.shutdown()
    thread.join()
    desk.server.server_close()


def pay(desk: Desk) -> bool:
    return asyncio.run(Phones(desk.url).pay("CODE", 2))


def test_a_guest_pays(desk: Desk) -> None:
    assert pay(desk) and pay(desk)
    assert desk.asked[0][0] == "/guests/points/CODE/2/payments"
    assert desk.asked[1] == ("/pay/cs_test_1", b"card=works")
    # Each has a phone of their own.
    assert len(set(desk.phones)) == 2


def test_guests_who_cant_pay(desk: Desk, caplog: pytest.LogCaptureFixture) -> None:
    desk.location = "/pay/cs_test_1?declined=True"
    assert not pay(desk)
    desk.status = 409
    assert not pay(desk)
    desk.status, desk.page = 201, "/c/pay/cs_live_1"
    desk.asked.clear()
    assert not pay(desk)
    assert "Stripe itself" in caplog.text
    # It never types a card number there.
    assert len(desk.asked) == 1
    desk.server.shutdown()
    desk.server.server_close()
    assert not pay(desk)


def visit() -> Visit:
    now = datetime.now(UTC)
    car = Car(KINDS["shop"].models[0], soc=40)
    return Visit(now + timedelta(seconds=0.1), now + timedelta(seconds=3), car, "A-1", True)


async def come(server: Server, *, works: bool, starts: bool) -> Station:
    async def pay(evse: int) -> bool:
        assert evse == 1
        if starts:
            answer = await server.tell("RemoteStartTransaction", connectorId=1, idTag="GUEST-1")
            assert answer == {"status": "Accepted"}
        return works

    station = Station(
        "S-1", Settings(points=1, pace=30), Talk16, visits=lambda _: [visit()], pay=pay
    )
    running = asyncio.create_task(station.run(server.address, "secret"))
    try:
        if starts:
            assert (await server.heard("StartTransaction"))["idTag"] == "GUEST-1"
            assert (await server.heard("StopTransaction"))["reason"] == "EVDisconnected"
        else:
            await server.heard("StatusNotification", lambda one: one["status"] == "Preparing")
        await server.heard("StatusNotification", lambda one: one["status"] == "Available")
        while station.points[0].car:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    finally:
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)
    return station


@pytest.mark.parametrize(
    ("works", "starts", "said"),
    [
        (True, True, "guests who paid and charged"),
        (False, False, "guests who drove on"),
        (True, False, "guests who drove on"),
    ],
)
def test_a_guest_at_a_station(
    works: bool, starts: bool, said: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("chargeweave_simulator.station.GUEST_WAITS", 1)

    async def everything() -> None:
        async with running(Talk16.subprotocol) as server:
            station = await come(server, works=works, starts=starts)
            assert station.troubles == {said: 1}
            # Nobody holds a card to the station.
            assert not [kind for kind, _ in server.messages if kind == "Authorize"]

    asyncio.run(everything())


@pytest.mark.parametrize(
    ("total", "captured", "refunded", "right"),
    [
        (535, 535, 0, True),
        (535, 700, 165, True),
        (535, 700, 0, False),
        (7000, 6000, 0, True),
        (49, 0, 0, True),
        (49, 49, 0, False),
        (0, 0, 0, True),
    ],
)
def test_what_a_guest_should_have_paid(
    total: int, captured: int, refunded: int, right: bool
) -> None:
    payment = {"captured": captured, "refunded": refunded, "reserved": 6000}
    assert (compare_payment(total, payment) is None) == right
