import socket

from fastapi.testclient import TestClient
from pydantic import PostgresDsn

from chargeweave.app import create_app
from chargeweave.config import Settings


def get_health(url: str) -> tuple[int, object]:
    with TestClient(create_app(Settings(database_url=PostgresDsn(url)))) as client:
        response = client.get("/healthz")
        return response.status_code, response.json()


def test_answers_when_the_database_does(database_url: str) -> None:
    assert get_health(database_url) == (200, {"database": "ok"})


def test_reports_an_unreachable_database() -> None:
    # Nothing listens on port 1.
    url = "postgresql://nobody@127.0.0.1:1/none"
    assert get_health(url) == (503, {"database": "unreachable"})


def test_reports_a_database_that_never_answers() -> None:
    # The connection is accepted, then nothing is ever sent.
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"postgresql://nobody@127.0.0.1:{silent.getsockname()[1]}/none"
        assert get_health(url) == (503, {"database": "unreachable"})
