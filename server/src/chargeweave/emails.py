"""The texts of the emails, in the person's language. Links open that language too."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from html import escape
from typing import TYPE_CHECKING

from chargeweave.mail import LOGO_CID, File, Mail
from chargeweave.models import User

if TYPE_CHECKING:  # it needs the accounts, and they need this
    from chargeweave.branding import Brand


@dataclass(frozen=True)
class Button:
    label: str
    url: str


def confirm_address(user: User, web_url: str, token: str) -> Mail:
    link = f"{web_url}/{user.locale}/verify-email?token={token}"
    if user.locale == "de":
        return _compose(
            user.email,
            "de",
            "Bestätigen Sie Ihre E-Mail-Adresse",
            f"Hallo {user.name},",
            "bitte bestätigen Sie Ihre E-Mail-Adresse für Chargeweave.",
            Button("E-Mail-Adresse bestätigen", link),
            "Der Link gilt 24 Stunden. Wenn Sie kein Konto angelegt haben, ignorieren Sie diese "
            "E-Mail bitte.",
        )
    return _compose(
        user.email,
        "en",
        "Confirm your email address",
        f"Hi {user.name},",
        "Please confirm your email address for Chargeweave.",
        Button("Confirm email address", link),
        "The link works for 24 hours. If you didn't create an account, please ignore this email.",
    )


def account_exists(user: User, web_url: str) -> Mail:
    sign_in = f"{web_url}/{user.locale}/sign-in"
    forgot = f"{web_url}/{user.locale}/forgot-password"
    if user.locale == "de":
        return _compose(
            user.email,
            "de",
            "Sie haben bereits ein Chargeweave-Konto",
            f"Hallo {user.name},",
            "jemand wollte mit dieser E-Mail-Adresse ein Konto anlegen, aber es gibt schon eins.",
            Button("Anmelden", sign_in),
            "Wenn Sie Ihr Passwort vergessen haben, wählen Sie ein neues:",
            Button("Neues Passwort", forgot),
            "Wenn Sie das nicht waren, können Sie diese E-Mail ignorieren.",
        )
    return _compose(
        user.email,
        "en",
        "You already have a Chargeweave account",
        f"Hi {user.name},",
        "Someone tried to create an account with this email address, but there already is one.",
        Button("Sign in", sign_in),
        "If you forgot your password, choose a new one:",
        Button("New password", forgot),
        "If this wasn't you, you can ignore this email.",
    )


def reset_password(user: User, web_url: str, token: str) -> Mail:
    link = f"{web_url}/{user.locale}/reset-password?token={token}"
    if user.locale == "de":
        return _compose(
            user.email,
            "de",
            "Neues Passwort für Chargeweave",
            f"Hallo {user.name},",
            "mit diesem Link wählen Sie ein neues Passwort.",
            Button("Neues Passwort wählen", link),
            "Der Link gilt eine Stunde. Danach müssen Sie sich auf allen Geräten neu anmelden. "
            "Wenn Sie kein neues Passwort angefordert haben, können Sie diese E-Mail ignorieren.",
        )
    return _compose(
        user.email,
        "en",
        "Choose a new Chargeweave password",
        f"Hi {user.name},",
        "Use this link to choose a new password.",
        Button("Choose a new password", link),
        "The link works for one hour. Afterwards you have to sign in again on every device. "
        "If you didn't ask for a new password, you can ignore this email.",
    )


def account_deleted(to: str, locale: str, person: str) -> Mail:
    if locale == "de":
        return _compose(
            to,
            "de",
            "Ihr Chargeweave-Konto ist gelöscht",
            f"Hallo {person},",
            "Ihr Konto wurde gelöscht. Sie können sich nicht mehr anmelden und bekommen keine "
            "E-Mails mehr von uns.",
            "Wenn Sie das nicht waren, sprechen Sie bitte sofort mit den Leuten in Ihrer "
            "Organisation: Dann hatte jemand Zugang zu Ihrem Konto.",
        )
    return _compose(
        to,
        "en",
        "Your Chargeweave account is deleted",
        f"Hi {person},",
        "Your account was deleted. You can't sign in any more, and we won't send you any more "
        "emails.",
        "If this wasn't you, talk to the people in your organisation right away: somebody had "
        "access to your account.",
    )


def organisation_deleted(to: str, locale: str, person: str, organisation: str, by: str) -> Mail:
    if locale == "de":
        return _compose(
            to,
            "de",
            f"{organisation} ist gelöscht",
            f"Hallo {person},",
            f"{by} hat die Organisation {organisation} bei Chargeweave gelöscht, mit allen "
            "Standorten, Stationen und Ladevorgängen. Niemand hat mehr Zugang.",
            "Buchungen, Rechnungen, Zahlungen und Abrechnungen bleiben gespeichert, bis zehn "
            "ganze Jahre vergangen sind.",
        )
    return _compose(
        to,
        "en",
        f"{organisation} is deleted",
        f"Hi {person},",
        f"{by} deleted the organisation {organisation} on Chargeweave, with all its sites, "
        "stations and charging sessions. Nobody has access any more.",
        "Bookings, invoices, payments and statements stay stored until ten whole years have "
        "passed.",
    )


def passkey_changed(
    to: str, locale: str, person: str, name: str, web_url: str, *, added: bool
) -> Mail:
    account = f"{web_url}/{locale}/account"
    forgot = f"{web_url}/{locale}/forgot-password"
    if locale == "de":
        what = "hinzugefügt" if added else "gelöscht"
        return _compose(
            to,
            "de",
            f"Passkey {what}",
            f"Hallo {person},",
            f"der Passkey „{name}“ wurde bei Ihrem Chargeweave-Konto {what}.",
            "Wenn Sie das waren, müssen Sie nichts tun. Sonst löschen Sie Passkeys, die Sie nicht "
            "kennen, und wählen Sie ein neues Passwort.",
            Button("Passkeys ansehen", account),
            Button("Neues Passwort", forgot),
        )
    what = "added" if added else "deleted"
    return _compose(
        to,
        "en",
        f"Passkey {what}",
        f"Hi {person},",
        f"The passkey “{name}” was {what} on your Chargeweave account.",
        "If this was you, there is nothing to do. If not, delete the passkeys you don't know and "
        "choose a new password.",
        Button("View your passkeys", account),
        Button("New password", forgot),
    )


def invitation(
    to: str, locale: str, inviter: str, organisation: str, web_url: str, token: str
) -> Mail:
    link = f"{web_url}/{locale}/invitation?token={token}"
    if locale == "de":
        return _compose(
            to,
            "de",
            f"Einladung zu {organisation} auf Chargeweave",
            "Hallo,",
            f"{inviter} lädt Sie ein, bei {organisation} auf Chargeweave mitzuarbeiten.",
            Button("Einladung ansehen", link),
            "Melden Sie sich mit dieser E-Mail-Adresse an oder legen Sie damit ein Konto an. Der "
            "Link gilt 7 Tage. Wenn Sie die Einladung nicht erwartet haben, können Sie diese "
            "E-Mail ignorieren.",
        )
    return _compose(
        to,
        "en",
        f"Join {organisation} on Chargeweave",
        "Hi,",
        f"{inviter} invited you to join {organisation} on Chargeweave.",
        Button("View the invitation", link),
        "Sign in with this email address, or create an account for it. The link works for 7 days. "
        "If you didn't expect this invitation, you can ignore this email.",
    )


def invoices(
    to: str,
    locale: str,
    organisation: str,
    page: str,
    files: tuple[File, ...],
    brand: Brand,
    logo: bytes | None,
) -> Mail:
    if locale == "de":
        mail = _compose(
            to,
            "de",
            f"Ihre Rechnung von {organisation}",
            "Hallo,",
            f"im Anhang finden Sie die Rechnung von {organisation} für Ihren Ladevorgang.",
            Button("Ladevorgang ansehen", page),
            "Wer diesen Link hat, kann den Beleg sehen. Ihre E-Mail-Adresse wurde nur für diese "
            "Nachricht verwendet und nicht gespeichert.",
            brand=brand,
        )
    else:
        mail = _compose(
            to,
            "en",
            f"Your invoice from {organisation}",
            "Hi,",
            f"Attached is the invoice from {organisation} for your charging session.",
            Button("View the session", page),
            "Whoever has this link can see the receipt. Your email address was used only for this "
            "message and wasn't stored.",
            brand=brand,
        )
    return replace(mail, files=files, logo=logo)


_ALARMS = {
    "en": {
        "offline": "not connected",
        "fault": "faulty",
        "unused": "unused for days",
        "at_risk": "won't have enough when it leaves",
    },
    "de": {
        "offline": "nicht verbunden",
        "fault": "gestört",
        "unused": "seit Tagen ungenutzt",
        "at_risk": "hat bei der Abfahrt nicht genug",
    },
}
# The website shows the rest.
_MOST_ALARMS = 20


def alarms(user: User, organisation: str, found: Sequence[tuple[str, str]], link: str) -> Mail:
    """`found` are the kinds of alarm and the names of the stations, sites or vehicles."""
    locale = "de" if user.locale == "de" else "en"
    count = len(found)
    lines = [f"{name}: {_ALARMS[locale][kind]}" for kind, name in found[:_MOST_ALARMS]]
    more = count - len(lines)
    if locale == "de":
        return _compose(
            user.email,
            "de",
            f"{organisation}: {lines[0]}" if count == 1 else f"{organisation}: {count} Alarme",
            f"Hallo {user.name},",
            f"bei {organisation} kümmert sich noch niemand um "
            f"{'diesen Alarm' if count == 1 else 'diese Alarme'}:",
            *lines,
            *([f"… und {more} weitere"] if more else []),
            Button("Alarme ansehen", link),
            "Wer sich kümmert, übernimmt den Alarm auf der Seite. Dort können Sie diese E-Mails "
            "auch abbestellen.",
        )
    return _compose(
        user.email,
        "en",
        f"{organisation}: {lines[0]}" if count == 1 else f"{organisation}: {count} alarms",
        f"Hi {user.name},",
        f"Nobody at {organisation} has taken {'this alarm' if count == 1 else 'these alarms'} yet:",
        *lines,
        *([f"… and {more} more"] if more else []),
        Button("View the alarms", link),
        "Whoever takes care of an alarm takes it on that page. You can also turn off these emails "
        "there.",
    )


def ticket(user: User, giver: str, organisation: str, number: int, title: str, link: str) -> Mail:
    if user.locale == "de":
        return _compose(
            user.email,
            "de",
            f"Ticket #{number}: {title}",
            f"Hallo {user.name},",
            f"{giver} hat Ihnen bei {organisation} ein Ticket gegeben: {title}",
            Button("Ticket ansehen", link),
        )
    return _compose(
        user.email,
        "en",
        f"Ticket #{number}: {title}",
        f"Hi {user.name},",
        f"{giver} gave you a ticket at {organisation}: {title}",
        Button("View the ticket", link),
    )


def _compose(
    to: str, locale: str, subject: str, *parts: str | Button, brand: Brand | None = None
) -> Mail:
    """With a brand, it looks as if it came from there."""
    text = "\n\n".join(
        part if isinstance(part, str) else f"{part.label}:\n{part.url}" for part in parts
    )
    sender = brand.name if brand else "Chargeweave"
    return Mail(to, subject, f"{text}\n\n{sender}\n", _html(locale, subject, parts, brand))


def _html(locale: str, subject: str, parts: tuple[str | Button, ...], brand: Brand | None) -> str:
    colours = brand.colours if brand else None
    fill, on_fill = (colours.fill, colours.on_fill) if colours else ("#2350f0", "#ffffff")
    # Tables and inline styles, because mail programs ignore much of what browsers can do.
    rows = "\n".join(
        _PARAGRAPH.format(escape(part))
        if isinstance(part, str)
        else _BUTTON.format(
            label=escape(part.label), url=escape(part.url), fill=fill, on_fill=on_fill
        )
        for part in parts
    )
    return _PAGE.format(locale=locale, subject=escape(subject), rows=rows, head=_head(brand))


def _head(brand: Brand | None) -> str:
    if brand is None:
        return _HEAD.format(ground="#0b1020", text="#ffffff", content=_MARK)
    logo = brand.logo
    if logo is None:
        return _HEAD.format(ground="#0b1020", text="#ffffff", content=escape(brand.name))
    ground, text = ("#0b1020", "#ffffff") if logo.on_dark else ("#ffffff", "#0b1020")
    scale = min(1, 40 / logo.height, 220 / logo.width)
    width, height = (max(1, round(side * scale)) for side in (logo.width, logo.height))
    content = _LOGO.format(name=escape(brand.name), width=width, height=height)
    return _HEAD.format(ground=ground, text=text, content=content)


_PARAGRAPH = '<p class="text" style="margin:0 0 16px;color:#0b1020">{}</p>'

# The address is there as well, for mail programs where the button can't be pressed.
_BUTTON = """\
<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px 0 12px"><tr>
<td style="border-radius:8px;background:{fill}">
<a href="{url}" style="display:inline-block;padding:12px 22px;color:{on_fill};font-weight:600;\
text-decoration:none">{label}</a>
</td></tr></table>
<p class="quiet" style="margin:0 0 24px;color:#4a5268;font-size:13px;\
word-break:break-all">{url}</p>"""

_HEAD = """\
<tr><td style="padding:20px 32px;border-radius:12px 12px 0 0;background:{ground};color:{text};\
font-size:19px;font-weight:600">{content}</td></tr>"""

_MARK = f"""\
<img src="cid:{LOGO_CID}" width="36" height="36" alt="" \
style="margin-right:12px;vertical-align:middle">Chargeweave"""

_LOGO = f"""\
<img src="cid:{LOGO_CID}" width="{{width}}" height="{{height}}" alt="{{name}}" \
style="display:block">"""

_PAGE = """\
<!doctype html>
<html lang="{locale}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="light dark">
<title>{subject}</title>
<style>
@media (prefers-color-scheme: dark) {{
  .page {{ background: #070b17 !important }}
  .card {{ background: #121930 !important }}
  .text {{ color: #f2f5fc !important }}
  .quiet {{ color: #a3aec8 !important }}
}}
</style>
</head>
<body class="page" style="margin:0;background:#f6f8fc">
<table role="presentation" class="page" width="100%" cellpadding="0" cellspacing="0" \
style="background:#f6f8fc"><tr><td align="center" style="padding:32px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" \
style="max-width:560px;font:16px/1.55 Geist,system-ui,-apple-system,'Segoe UI',Arial,sans-serif">
{head}
<tr><td class="card" style="padding:32px 32px 16px;border-radius:0 0 12px 12px;background:#ffffff">
{rows}
</td></tr>
</table>
</td></tr></table>
</body>
</html>
"""
