"""Sends email through an SMTP server, such as Mailpit in development."""

import asyncio
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from typing import Protocol

from chargeweave.config import Settings

# Sent along with every email, so opening one loads nothing from the internet.
LOGO_CID = "logo@chargeweave"
_LOGO = Path(__file__).with_name("email-logo.png").read_bytes()


@dataclass(frozen=True)
class File:
    name: str
    pdf: bytes


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    body: str
    html: str
    files: tuple[File, ...] = ()
    # As PNG, instead of Chargeweave's.
    logo: bytes | None = None


class Mailer(Protocol):
    async def send(self, mail: Mail) -> None: ...


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send(self, mail: Mail) -> None:
        await asyncio.to_thread(self._send, mail)

    def _send(self, mail: Mail) -> None:
        s = self._settings
        message = EmailMessage()
        message["From"] = s.smtp_from
        message["To"] = mail.to
        message["Subject"] = mail.subject
        message["Date"] = formatdate(localtime=True)
        message["Message-ID"] = make_msgid(domain=message["From"].addresses[0].domain)
        message.set_content(mail.body)
        page = EmailMessage()
        page.set_content(mail.html, subtype="html")
        page.add_related(
            mail.logo or _LOGO, "image", "png", cid=f"<{LOGO_CID}>", disposition="inline"
        )
        message.make_alternative()
        message.attach(page)
        for file in mail.files:
            message.add_attachment(file.pdf, "application", "pdf", filename=file.name)
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_username:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(s.smtp_username, s.smtp_password.get_secret_value())
            smtp.send_message(message)
