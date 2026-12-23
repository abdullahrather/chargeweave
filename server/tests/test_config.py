import pytest
from pydantic import ValidationError

from chargeweave.config import Settings


def test_reads_the_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@localhost/db")
    assert str(Settings().database_url) == "postgresql://user@localhost/db"  # type: ignore[call-arg]


def test_needs_a_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings()  # type: ignore[call-arg]


def test_keeps_the_password_out_of_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql://user:hunter2@localhost/db")
    with pytest.raises(ValidationError) as error:
        Settings()  # type: ignore[call-arg]
    assert "hunter2" not in str(error.value)
