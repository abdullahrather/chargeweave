import os
import re
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from sqlalchemy import Engine, create_engine, text

from chargeweave import changes
from chargeweave.app import create_app
from chargeweave.balancing import Balancer
from chargeweave.config import Settings
from chargeweave.database import Sessions, psycopg_url
from chargeweave.mail import Mail
from chargeweave.migrate import migrate

# The PostgreSQL that `docker compose up -d postgres` starts, unless CI names another. The tests
# make their own database in it.
SERVER = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://chargeweave:chargeweave@localhost:5436/chargeweave"
)
TEST_DATABASE = "chargeweave_test"


def _url(**changes: Any) -> str:
    url = psycopg_url(SERVER).set(drivername="postgresql", database=TEST_DATABASE)
    return url.set(**changes).render_as_string(hide_password=False)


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
        connection.execute(text("TRUNCATE users, organisations, rate_limits, gateways CASCADE"))
    return _app_url()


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
        response = self._client.request(method, path, json=body, headers=headers)
        assert self._client.portal
        self._client.portal.call(self._app.state.background.finish)
        is_json = response.content and "event-stream" not in response.headers["content-type"]
        return response.status_code, response.json() if is_json else None

    def come_from(self, address: str) -> None:
        """The next requests come from this network address."""
        self._client._transport.client = (address, 50000)  # type: ignore[attr-defined]

    def post(self, path: str, want: int, auth: str = "", **body: Any) -> Any:
        status, answer = self.call("POST", path, body, auth)
        assert status == want, answer
        return answer

    def contract(self) -> Any:
        return self.call("GET", "/openapi.json")[1]

    def in_server(self, work: Callable[[Sessions], Awaitable[None]]) -> None:
        """Runs a job of the server with its own database connection."""
        assert self._client.portal
        self._client.portal.call(work, self._app.state.sessions)

    def organisation(self, token: str, name: str = "Nordlicht Laden") -> str:
        return str(self.post("/organisations", 201, auth=token, name=name)["id"])

    def join(self, owner: str, organisation: str, email: str, role: str) -> str:
        """Makes an account that is a member with the role, and returns a signed-in token."""
        token = self.account(email)
        self.post(f"/organisations/{organisation}/invitations", 202, owner, email=email, role=role)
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

    async def nothing(_: Balancer) -> None:
        """Power is shared when a test asks for it, see test_balancing.py."""

    monkeypatch.setattr(Balancer, "run", nothing)
    outbox = Outbox()
    settings = Settings(database_url=PostgresDsn(database_url), web_url="http://web.test/")
    app = create_app(settings, outbox)
    with TestClient(app) as client:
        yield Api(app, client, outbox)
