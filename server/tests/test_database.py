import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import ProgrammingError

from chargeweave.database import psycopg_url
from chargeweave.migrate import migrate
from chargeweave.models import Base


def test_the_models_match_the_migrated_tables(owner: Engine) -> None:
    with owner.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_server_default": True})
        assert compare_metadata(context, Base.metadata) == []


def test_the_server_can_not_change_tables(database_url: str) -> None:
    engine = create_engine(psycopg_url(database_url))
    for statement in ("DROP TABLE users", "CREATE TABLE extra (id int)", "TRUNCATE users"):
        with engine.connect() as connection, pytest.raises(ProgrammingError):
            connection.execute(text(statement))
    engine.dispose()


def test_migrating_again_changes_nothing(owner: Engine, database_url: str) -> None:
    migrate(owner.url.render_as_string(hide_password=False), database_url)


def test_migrating_wants_the_restricted_role(owner: Engine) -> None:
    url = owner.url.render_as_string(hide_password=False)
    with pytest.raises(SystemExit, match="chargeweave_app"):
        migrate(url, url)
