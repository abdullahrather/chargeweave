import base64
import io
import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from unittest.mock import AsyncMock

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import ASGITransport, AsyncClient
from PIL import Image
from pydantic import PostgresDsn, SecretStr
from sqlalchemy import Engine, create_engine, text

from chargeweave import changes, deliveries, prices
from chargeweave.ai.model import Call, Found, Message, Reply, Tool
from chargeweave.app import create_app
from chargeweave.config import Settings
from chargeweave.database import Sessions, psycopg_url
from chargeweave.mail import Mail
from chargeweave.migrate import migrate
from chargeweave.roaming import fetching, pushing, remote
from chargeweave.roaming.outside import NONE, _data_of, numbered

# The PostgreSQL that `docker compose up -d postgres` starts, unless CI names another. The tests
# make their own database in it.
SERVER = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://chargeweave:chargeweave@localhost:5436/chargeweave"
)
TEST_DATABASE = "chargeweave_test"


def _url(**changes: Any) -> str:
    url = psycopg_url(SERVER).set(drivername="postgresql", database=TEST_DATABASE)
    return url.set(**changes).render_as_string(hide_password=False)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--ask-the-model", action="store_true", help="See test_ai_answers.py.")
    parser.addoption("--record", action="store_true", help="See test_ai_answers.py.")


@pytest.fixture(scope="session")
def owner() -> Iterator[Engine]:
    """A new, migrated database, connected as its owner."""
    server = create_engine(psycopg_url(SERVER), isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DATABASE}"))
    server.dispose()
    migrate(_url(), _app_url())
    engine = create_engine(psycopg_url(_url()))
    yield engine
    engine.dispose()


def _app_url() -> str:
    return _url(username="chargeweave_app", password="chargeweave")


@pytest.fixture
def database_url(owner: Engine) -> str:
    """An empty database, for the role the server uses."""
    with owner.begin() as connection:
        tables = "users, organisations, rate_limits, gateways, exchange_prices"
        connection.execute(text(f"TRUNCATE {tables} CASCADE"))
    return _app_url()


class Scripted:
    """An AI model that says what a test has written down for it."""

    name = "scripted"
    provider = "Nobody"

    def __init__(self) -> None:
        # Each is what it says next: a text, lookups with their arguments, or why it doesn't answer.
        self.script: list[str | list[tuple[str, Any]] | Exception] = []
        # What it got to read, each time.
        self.asked: list[list[Message]] = []
        self.tools: list[str] = []

    async def say(
        self, instructions: str, tools: Sequence[Tool], messages: Sequence[Message]
    ) -> AsyncIterator[str | Reply]:
        self.asked.append([*messages])
        self.tools = [tool.name for tool in tools]
        said = self.script.pop(0)
        if isinstance(said, Exception):
            yield "Half of"
            raise said
        if isinstance(said, str):
            for word in said.split(" "):
                yield f"{word} "
            yield Reply({"role": "assistant", "content": said}, [], 100, 10)
            return
        calls = [Call(f"call-{i}", name, arguments) for i, (name, arguments) in enumerate(said)]
        yield Reply({"role": "assistant", "content": str(said)}, calls, 100, 10)

    def results(self, found: Sequence[Found]) -> list[Message]:
        return [{"role": "tool", "content": one.text, "failed": one.failed} for one in found]


@dataclass
class Outbox:
    """Keeps emails instead of sending them."""

    sent: list[Mail] = field(default_factory=list)

    async def send(self, mail: Mail) -> None:
        self.sent.append(mail)

    def last_token(self, address: str) -> str:
        """The token in the last link sent to the address."""
        body = [mail.body for mail in self.sent if mail.to == address][-1]
        match = re.search(r"token=([\w-]+)", body)
        assert match, body
        return match[1]


class Api:
    """Calls the API like a client would, and waits for what it does in the background."""

    def __init__(self, app: FastAPI, client: TestClient, outbox: Outbox) -> None:
        self._app = app
        self._client = client
        self.outbox = outbox

    def call(self, method: str, path: str, body: Any = None, token: str = "") -> tuple[int, Any]:
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        sent = {"content": body} if isinstance(body, bytes) else {"json": body}
        response = self._client.request(method, path, headers=headers, **sent)
        assert self._client.portal
        self._client.portal.call(self._app.state.background.finish)
        if response.headers.get("content-type") in ("image/jpeg", "application/zip"):
            return response.status_code, response.content
        is_json = response.content and "json" in response.headers.get("content-type", "")
        return response.status_code, response.json() if is_json else response.text or None

    def come_from(self, address: str) -> None:
        """The next requests come from this network address."""
        self._client._transport.client = (address, 50000)  # type: ignore[attr-defined]

    def post(self, path: str, want: int, auth: str = "", **body: Any) -> Any:
        status, answer = self.call("POST", path, body, auth)
        assert status == want, answer
        return answer

    @property
    def ai(self) -> Scripted:
        model = self._app.state.ai
        assert isinstance(model, Scripted)
        return model

    def without_ai(self) -> None:
        self._app.state.ai = None

    def contract(self) -> Any:
        return self.call("GET", "/openapi.json")[1]

    def in_server(self, work: Callable[[Sessions], Awaitable[None]]) -> None:
        """Runs a job of the server with its own database connection."""
        assert self._client.portal
        self._client.portal.call(work, self._app.state.sessions)

    def organisation(self, token: str, name: str = "Nordlicht Laden") -> str:
        return str(self.post("/organisations", 201, auth=token, name=name)["id"])

    def join(self, owner: str, organisation: str, email: str, role: str, **more: str) -> str:
        """Makes an account that is a member with the role, and returns a signed-in token."""
        token = self.account(email)
        invited = {"email": email, "role": role} | more
        self.post(f"/organisations/{organisation}/invitations", 202, owner, **invited)
        self.post("/invitations/accept", 200, token, token=self.outbox.last_token(email))
        return token

    def me(self, token: str) -> int:
        return self.call("GET", "/me", token=token)[0]

    def sign_up(self, email: str, password: str = "long enough pw") -> None:
        body = {"email": email, "password": password, "name": "Mira", "locale": "en"}
        self.post("/auth/sign-up", 202, **body)

    def sign_in(self, email: str, password: str = "long enough pw") -> str:
        answer = self.post("/auth/sign-in", 200, email=email, password=password)
        return str(answer["token"])

    def account(self, email: str, password: str = "long enough pw") -> str:
        """Makes a confirmed account and returns a signed-in token."""
        self.sign_up(email, password)
        self.post("/auth/verify-email", 204, token=self.outbox.last_token(email))
        return self.sign_in(email, password)


@pytest.fixture
def api(database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Api]:
    # The test client only hands over an answer that has ended.
    monkeypatch.setattr(changes, "MOST_SECONDS", 0.0)
    # No test asks for prices on the internet.
    monkeypatch.setattr(prices.Keeper, "run", AsyncMock())
    # Partners are told when a test wants it.
    monkeypatch.setattr(pushing.Pusher, "run", AsyncMock())
    monkeypatch.setattr(fetching.Reader, "run", AsyncMock())
    monkeypatch.setattr(remote.Answerer, "run", AsyncMock())
    monkeypatch.setattr(deliveries.Sender, "run", AsyncMock())

    outbox = Outbox()
    settings = Settings(
        database_url=PostgresDsn(database_url),
        web_url="http://web.test/",
        secrets_key=SecretStr(Fernet.generate_key().decode()),
        roaming_url="http://partners.test/ocpi",
        # Whatever is set where the tests run, they ask no real model.
        anthropic_api_key=SecretStr(""),
        ai_url="",
        ai_questions_a_day=5,
    )

    async def ask(
        method: str, url: str, token: str, body: Any, headers: Mapping[str, str] = NONE
    ) -> Any:
        """Partners are other organisations on the same server."""
        encoded = base64.b64encode(token.encode()).decode()
        async with AsyncClient(transport=ASGITransport(app)) as partner:
            shown = {**numbered(headers), "Authorization": f"Token {encoded}"}
            answer = await partner.request(method, url, headers=shown, json=body)
        return _data_of(answer.status_code, answer.content)

    app = create_app(settings, outbox, ask, Scripted())
    with TestClient(app) as client:
        yield Api(app, client, outbox)


def picture(width: int = 40, height: int = 30, kind: str = "JPEG", **more: Any) -> bytes:
    """A photo as somebody would send it: red on the left, blue on the right."""
    image = Image.new("RGB", (width, height), "red")
    image.paste("blue", (width // 2, 0, width, height))
    out = io.BytesIO()
    image.save(out, kind, **more)
    return out.getvalue()
