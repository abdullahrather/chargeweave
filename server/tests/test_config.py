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


def test_the_old_name_of_the_secrets_key_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@localhost/db")
    monkeypatch.setenv("ROAMING_KEY", "old")
    assert Settings().secrets_key.get_secret_value() == "old"  # type: ignore[call-arg]
    monkeypatch.setenv("SECRETS_KEY", "new")
    assert Settings().secrets_key.get_secret_value() == "new"  # type: ignore[call-arg]
