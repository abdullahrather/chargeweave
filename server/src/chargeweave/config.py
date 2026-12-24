"""The server's settings, read from the environment."""

from pydantic import PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # An error about a mistyped address must not print the password in it.
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    # Connects as chargeweave_app, which can't change tables. See migrate.py.
    database_url: PostgresDsn
    # Where the website runs, for the links in emails.
    web_url: str = "http://localhost:3000"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "Chargeweave <no-reply@chargeweave.example>"
    # With a username, the server signs in, and only over an encrypted connection.
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    # Without a key, guests can't pay.
    stripe_key: SecretStr = SecretStr("")
    stripe_webhook_secret: SecretStr = SecretStr("")
    stripe_url: str = "https://api.stripe.com"
    # The file with a Firebase service account's key. Without it, phones aren't told anything.
    firebase_credentials: str = ""
