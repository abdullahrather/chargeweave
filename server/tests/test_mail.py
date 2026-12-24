import asyncio
import email
import socketserver
import threading
from email import policy

from pydantic import PostgresDsn

from chargeweave.config import Settings
from chargeweave.mail import LOGO_CID, File, Mail, SmtpMailer


class SmtpServer(socketserver.StreamRequestHandler):
    """Just enough SMTP to receive one message."""

    received = b""

    def handle(self) -> None:
        self.wfile.write(b"220 ready\r\n")
        while line := self.rfile.readline():
            if line.lower().startswith(b"data"):
                self.wfile.write(b"354 go on\r\n")
                while (part := self.rfile.readline()) != b".\r\n":
                    type(self).received += part
            self.wfile.write(b"221 bye\r\n" if line.lower().startswith(b"quit") else b"250 ok\r\n")


def test_sends_over_smtp() -> None:
    with socketserver.TCPServer(("127.0.0.1", 0), SmtpServer) as server:
        threading.Thread(target=server.handle_request).start()
        settings = Settings(
            database_url=PostgresDsn("postgresql://localhost/unused"),
            smtp_host="127.0.0.1",
            smtp_port=server.server_address[1],
        )
        file = File("invoice.pdf", b"%PDF")
        body = "Grüße,\n\nChargeweave\n"
        mail = Mail("mira@example.com", "Bestätigen", body, "<p>Grüße</p>", (file,))
        asyncio.run(SmtpMailer(settings).send(mail))
    message = email.message_from_bytes(SmtpServer.received, policy=policy.default)
    assert message["From"] == "Chargeweave <no-reply@chargeweave.example>"
    assert (message["To"], message["Subject"]) == (mail.to, mail.subject)
    assert message["Message-ID"].endswith("@chargeweave.example>")
    letter, attached = message.iter_parts()
    assert (attached.get_filename(), attached.get_content()) == (file.name, file.pdf)
    text, page = letter.iter_parts()
    assert text.get_content().replace("\r\n", "\n") == mail.body
    html, logo = page.iter_parts()
    assert html.get_content().strip() == mail.html
    assert (logo.get_content_type(), logo["Content-ID"]) == ("image/png", f"<{LOGO_CID}>")
