"""The texts of the account emails, in the person's language. Links open that language too."""

from chargeweave.mail import Mail
from chargeweave.models import User


def confirm_address(user: User, web_url: str, token: str) -> Mail:
    link = f"{web_url}/{user.locale}/verify-email?token={token}"
    if user.locale == "de":
        return Mail(
            user.email,
            "Bestätigen Sie Ihre E-Mail-Adresse",
            f"""Hallo {user.name},

bitte bestätigen Sie Ihre E-Mail-Adresse für Chargeweave:

{link}

Der Link gilt 24 Stunden. Wenn Sie kein Konto angelegt haben, ignorieren Sie diese E-Mail bitte.

Chargeweave
""",
        )
    return Mail(
        user.email,
        "Confirm your email address",
        f"""Hi {user.name},

please confirm your email address for Chargeweave:

{link}

The link works for 24 hours. If you didn't create an account, please ignore this email.

Chargeweave
""",
    )


def account_exists(user: User, web_url: str) -> Mail:
    sign_in = f"{web_url}/{user.locale}/sign-in"
    forgot = f"{web_url}/{user.locale}/forgot-password"
    if user.locale == "de":
        return Mail(
            user.email,
            "Sie haben bereits ein Chargeweave-Konto",
            f"""Hallo {user.name},

jemand wollte mit dieser E-Mail-Adresse ein Konto anlegen, aber es gibt schon eins.

Anmelden: {sign_in}
Passwort vergessen: {forgot}

Wenn Sie das nicht waren, können Sie diese E-Mail ignorieren.

Chargeweave
""",
        )
    return Mail(
        user.email,
        "You already have a Chargeweave account",
        f"""Hi {user.name},

someone tried to create an account with this email address, but there already is one.

Sign in: {sign_in}
Forgot your password: {forgot}

If this wasn't you, you can ignore this email.

Chargeweave
""",
    )


def reset_password(user: User, web_url: str, token: str) -> Mail:
    link = f"{web_url}/{user.locale}/reset-password?token={token}"
    if user.locale == "de":
        return Mail(
            user.email,
            "Neues Passwort für Chargeweave",
            f"""Hallo {user.name},

mit diesem Link wählen Sie ein neues Passwort:

{link}

Der Link gilt eine Stunde. Danach müssen Sie sich auf allen Geräten neu anmelden. Wenn Sie kein
neues Passwort angefordert haben, können Sie diese E-Mail ignorieren.

Chargeweave
""",
        )
    return Mail(
        user.email,
        "Choose a new Chargeweave password",
        f"""Hi {user.name},

use this link to choose a new password:

{link}

The link works for one hour. Afterwards you have to sign in again on every device. If you didn't
ask for a new password, you can ignore this email.

Chargeweave
""",
    )


def invitation(
    to: str, locale: str, inviter: str, organisation: str, web_url: str, token: str
) -> Mail:
    link = f"{web_url}/{locale}/invitation?token={token}"
    if locale == "de":
        return Mail(
            to,
            f"Einladung zu {organisation} auf Chargeweave",
            f"""Hallo,

{inviter} lädt Sie ein, bei {organisation} auf Chargeweave mitzuarbeiten. So nehmen Sie an:

{link}

Melden Sie sich mit dieser E-Mail-Adresse an oder legen Sie damit ein Konto an. Der Link gilt
7 Tage. Wenn Sie die Einladung nicht erwartet haben, können Sie diese E-Mail ignorieren.

Chargeweave
""",
        )
    return Mail(
        to,
        f"Join {organisation} on Chargeweave",
        f"""Hi,

{inviter} invited you to join {organisation} on Chargeweave. Accept with this link:

{link}

Sign in with this email address, or create an account for it. The link works for 7 days. If you
didn't expect this invitation, you can ignore this email.

Chargeweave
""",
    )
