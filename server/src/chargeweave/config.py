"""The server's settings, read from the environment."""

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # An error about a mistyped address must not print the password in it.
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    database_url: PostgresDsn
