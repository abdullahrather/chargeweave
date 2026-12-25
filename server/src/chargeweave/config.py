"""The server's settings, read from the environment."""

from pydantic import AliasChoices, Field, PostgresDsn, SecretStr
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
    # Who answers questions about the network. Without a key or an address, nobody does.
    # With Anthropic's key it is Claude. With an address it is any model behind OpenAI's interface,
    # such as http://localhost:11434/v1 for Ollama, and then the model has to be named.
    anthropic_api_key: SecretStr = SecretStr("")
    ai_url: str = ""
    ai_key: SecretStr = SecretStr("")
    ai_model: str = ""
    # For each organisation.
    ai_questions_a_day: int = Field(default=200, ge=1)
    # Encrypts what the server has to keep but nobody may read: the tokens that roaming partners
    # gave us, what webhooks are signed with, and our secrets at the providers of single sign-on.
    # Without it, there is none of them.
    # Make one with Fernet.generate_key() of cryptography.fernet.
    # It was called ROAMING_KEY until v0.13, and servers that still say so must not lose roaming.
    secrets_key: SecretStr = Field(
        default=SecretStr(""), validation_alias=AliasChoices("secrets_key", "roaming_key")
    )
    # Where partners reach this server.
    roaming_url: str = "http://localhost:8400/ocpi"
    # Only for trying it out: partners may then be on this machine or network, without TLS.
    roaming_private_partners: bool = False
    # Where identity providers reach this server, to say who the members of an organisation are.
    scim_url: str = "http://localhost:8400/scim/v2"
    # Identity providers for single sign-on may then be on this machine or network, without TLS.
    # Whoever owns an organisation can make the server ask there, so not where strangers sign up.
    sso_private_providers: bool = False
