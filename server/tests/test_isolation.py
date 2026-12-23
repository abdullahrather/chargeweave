"""Row-level security itself, without the API's own checks in front of it."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from chargeweave.app import create_app
from chargeweave.config import Settings
from chargeweave.database import psycopg_url

from .conftest import Api

# Tables that belong to no organisation. Everything else has to be kept apart.
SHARED = {"users", "sessions", "email_tokens", "rate_limits", "alembic_version"}


@pytest.fixture
def app_db(database_url: str) -> Iterator[Connection]:
    """A connection with the server's own role."""
    engine = create_engine(psycopg_url(database_url))
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def tenant_tables(owner: Engine) -> dict[str, str]:
    """Every table that belongs to organisations, with the column that says to which."""
    with owner.connect() as db:
        names = set(db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")))
    return {n: "id" if n == "organisations" else "organisation_id" for n in names - SHARED}


def enter(db: Connection, organisation: str) -> None:
    db.execute(
        text("SELECT set_config('chargeweave.organisation_id', :id, true)"), {"id": organisation}
    )


def test_every_table_of_organisations_has_row_level_security(owner: Engine) -> None:
    with owner.connect() as db:
        secured = set(db.scalars(text("SELECT relname FROM pg_class WHERE relrowsecurity")))
    assert set(tenant_tables(owner)) == secured


def test_no_query_crosses_organisations(api: Api, owner: Engine, app_db: Connection) -> None:
    mira = api.account("mira@example.com")
    ours, theirs = api.organisation(mira, "Ours"), api.organisation(mira, "Theirs")
    for organisation in (ours, theirs):
        api.post(
            f"/organisations/{organisation}/invitations",
            202,
            mira,
            email="jonas@example.com",
            role="viewer",
        )
        base = f"/organisations/{organisation}"
        site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
        station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
        with owner.begin() as db:
            for insert in (
                "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
                " VALUES (:organisation, :station, 1, 1, 'available')",
                "INSERT INTO station_messages (organisation_id, station_id, from_station, content)"
                " VALUES (:organisation, :station, true, '[]')",
                "INSERT INTO charging_sessions"
                " (organisation_id, station_id, transaction_id, started_at)"
                " VALUES (:organisation, :station, '1', now())",
                "INSERT INTO station_commands (organisation_id, station_id, command)"
                " VALUES (:organisation, :station, '{}')",
            ):
                db.execute(text(insert), {"organisation": organisation, "station": station["id"]})
    for table, column in tenant_tables(owner).items():
        rows = text(f"SELECT DISTINCT {column}::text FROM {table}")
        with owner.connect() as db:
            assert set(db.scalars(rows)) == {ours, theirs}, f"{table} needs rows of both here"

        # Without an organisation there is nothing, in one there is only its own.
        with app_db.begin():
            assert list(app_db.scalars(rows)) == [], table
        with app_db.begin():
            enter(app_db, ours)
            assert list(app_db.scalars(rows)) == [ours], table

        for statement in (
            f"UPDATE {table} SET {column} = {column} WHERE {column} = '{theirs}'",
            f"DELETE FROM {table} WHERE {column} = '{theirs}'",
        ):
            transaction = app_db.begin()
            enter(app_db, ours)
            try:
                assert app_db.execute(text(statement)).rowcount == 0, statement
            except ProgrammingError as error:
                assert "permission denied" in str(error)
            transaction.rollback()


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO organisations (id, name) VALUES (:theirs, 'x')",
        "INSERT INTO memberships (organisation_id, user_id, role)"
        " SELECT :theirs, id, 'owner' FROM users",
        "INSERT INTO invitations (organisation_id, email, role, token_hash, expires_at)"
        " VALUES (:theirs, 'x', 'owner', 'x', now())",
        "INSERT INTO audit_log (organisation_id, action, details) VALUES (:theirs, 'x', '{}')",
        "UPDATE memberships SET organisation_id = :theirs",
        "INSERT INTO sites (organisation_id, name, address) VALUES (:theirs, 'x', '')",
        "INSERT INTO stations (organisation_id, site_id, name, identity, password_hash)"
        " VALUES (:theirs, uuidv7(), 'x', 'x', '')",
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
        " VALUES (:theirs, uuidv7(), 1, 1, 'available')",
        "INSERT INTO station_messages (organisation_id, station_id, from_station, content)"
        " VALUES (:theirs, uuidv7(), true, '[]')",
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, started_at)"
        " VALUES (:theirs, uuidv7(), '1', now())",
        "INSERT INTO station_commands (organisation_id, station_id, command)"
        " VALUES (:theirs, uuidv7(), '{}')",
    ],
)
def test_nothing_can_be_written_into_another_organisation(
    api: Api, app_db: Connection, statement: str
) -> None:
    mira = api.account("mira@example.com")
    ours = api.organisation(mira)
    with app_db.begin():
        enter(app_db, ours)
        with pytest.raises(DBAPIError, match="row-level security"):
            app_db.execute(text(statement), {"theirs": uuid4()})


def test_a_station_can_not_be_at_the_site_of_another_organisation(
    api: Api, app_db: Connection
) -> None:
    mira = api.account("mira@example.com")
    ours, theirs = api.organisation(mira), api.organisation(mira)
    site = api.post(f"/organisations/{theirs}/sites", 201, mira, name="Pier", address="Kiel")["id"]
    with app_db.begin():
        enter(app_db, ours)
        with pytest.raises(IntegrityError, match="foreign key"):
            app_db.execute(
                text(
                    "INSERT INTO stations (organisation_id, site_id, name, identity, password_hash)"
                    " VALUES (:ours, :site, 'x', 'x', '')"
                ),
                {"ours": ours, "site": site},
            )


def test_the_audit_log_can_not_be_changed(api: Api, app_db: Connection) -> None:
    ours = api.organisation(api.account("mira@example.com"))
    for statement in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log"):
        with app_db.begin():
            enter(app_db, ours)
            with pytest.raises(ProgrammingError, match="permission denied"):
                app_db.execute(text(statement))


def test_the_server_does_not_start_as_a_role_that_sees_everything(owner: Engine) -> None:
    url = owner.url.set(drivername="postgresql").render_as_string(hide_password=False)
    app = create_app(Settings(database_url=PostgresDsn(url)))
    with pytest.raises(RuntimeError, match="chargeweave_app"), TestClient(app):
        pass
