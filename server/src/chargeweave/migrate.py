"""Brings the database up to date: `python -m chargeweave.migrate`.

It connects with MIGRATION_DATABASE_URL, as the owner of the tables. The server itself connects as
the role chargeweave_app, which can only read and write rows. If that role is missing, it is
created with the password in DATABASE_URL.
"""

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text

from chargeweave.database import psycopg_url

APP_ROLE = "chargeweave_app"


class MigrationSettings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    migration_database_url: PostgresDsn
    database_url: PostgresDsn


def migrate(owner_url: str, app_url: str) -> None:
    app = psycopg_url(app_url)
    if app.username != APP_ROLE:
        raise SystemExit(f"DATABASE_URL must connect as {APP_ROLE}, not as {app.username}")

    engine = create_engine(psycopg_url(owner_url), hide_parameters=True)
    with engine.begin() as connection:
        # Two servers starting at once must not migrate at once.
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtext('chargeweave migrate'))"))
        role = text("SELECT 1 FROM pg_roles WHERE rolname = :role")
        if connection.scalar(role, {"role": APP_ROLE}) is None:
            create = sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(APP_ROLE), sql.Literal(app.password)
            )
            driver = connection.connection.driver_connection
            assert isinstance(driver, psycopg.Connection)  # noqa: S101  # what the URL asks for
            driver.execute(create)
        config = Config()
        config.set_main_option("script_location", "chargeweave:migrations")
        config.set_main_option("path_separator", "os")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    engine.dispose()


if __name__ == "__main__":
    settings = MigrationSettings()  # type: ignore[call-arg]  # filled from the environment
    migrate(str(settings.migration_database_url), str(settings.database_url))
    print("The database is up to date.")
