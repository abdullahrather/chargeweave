"""Requests that are too large."""

import asyncio
import json

import pytest
from starlette.types import Message, Receive, Scope, Send

from chargeweave.bodies import MOST_BYTES, Bounded

from .conftest import Api

PART = 100_000


@pytest.mark.parametrize("path", ["/auth/sign-in", "/nowhere"])
def test_nobody_can_fill_the_memory(api: Api, path: str) -> None:
    for size, wanted in ((MOST_BYTES, 422), (MOST_BYTES + 1, 413)):
        status, problem = api.call("POST", path, b" " * size)
        if path == "/nowhere" and size == MOST_BYTES:
            wanted = 404
        assert status == wanted
        if status == 413:
            assert problem["code"] == "too_large"


@pytest.mark.parametrize("said", [None, 10, 10 * MOST_BYTES])
def test_no_more_is_read_than_allowed(said: int | None) -> None:
    """Whether the request says how long it is, lies about it, or just goes on."""
    read = held = 0
    answered: list[Message] = []

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        nonlocal held
        while (message := await receive())["type"] == "http.request":
            held += len(message["body"])
        await send({"type": "http.response.start", "status": 400, "headers": []})
        await send({"type": "http.response.body", "body": b"cut off"})

    async def receive() -> Message:
        nonlocal read
        read += PART
        assert read <= MOST_BYTES + PART
        return {"type": "http.request", "body": b" " * PART, "more_body": True}

    async def send(message: Message) -> None:
        answered.append(message)

    headers = [] if said is None else [(b"content-length", str(said).encode())]
    scope = {"type": "http", "method": "POST", "path": "/auth/sign-in", "headers": headers}
    asyncio.run(Bounded(app)(scope, receive, send))
    assert [message.get("status") for message in answered] == [413, None]
    assert json.loads(answered[1]["body"])["code"] == "too_large"
    assert held <= MOST_BYTES
    if said == 10 * MOST_BYTES:
        assert read == 0


def test_what_the_database_cannot_keep(api: Api) -> None:
    """A zero byte, in an address, a plain text and in JSON."""
    mira = api.account("mira@example.com")
    base = f"/organisations/{api.organisation(mira)}"
    step = {"text": "Look\0"}
    for method, path, body in (
        ("GET", "/guests/points/%00/1", None),
        ("GET", f"{base}/station-settings/stations?vendor=%00&model=x", None),
        ("POST", f"{base}/checklists", {"name": "Yearly", "steps": [step]}),
    ):
        status, problem = api.call(method, path, body, mira)
        assert (status, problem["code"]) == (422, "invalid"), path
