"""Asks the API everything that its contract allows, and much that it doesn't.

No request may end in an error of the server's own. It runs against the server from compose.yaml,
in an organisation of its own:

    docker compose up -d --build server mailpit
    python interop/fuzz.py --seconds 300
"""

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API = os.environ.get("API_URL", "http://localhost:8400")
MAIL = os.environ.get("MAILPIT_URL", "http://localhost:8027")
CONTRACT = Path(__file__).parent.parent / "api" / "openapi.json"
SCHEMATHESIS = "schemathesis==4.36.5"
# They would end the run, or never end themselves.
NOT_ASKED = (
    *("deleteOrganisation", "deleteMe", "signOut", "removeMember", "deleteSite"),
    "followChanges",
)


# Another visitor in each run, because the server allows only so many tries from one address.
VISITOR = f"10.{secrets.randbelow(256)}.{secrets.randbelow(256)}.{secrets.randbelow(254) + 1}"


def ask(method: str, url: str, body: Any = None, token: str = "") -> Any:
    headers = {"Content-Type": "application/json", "X-Forwarded-For": VISITOR} | (
        {"Authorization": f"Bearer {token}"} if token else {}
    )
    content = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, content, headers, method=method)
    with urllib.request.urlopen(request, timeout=30) as answer:
        text = answer.read()
    return json.loads(text) if text else None


def link_for(address: str) -> str:
    """The token in the email that confirms the address."""
    query = urllib.parse.urlencode({"query": f"to:{address}"})
    for _ in range(50):
        for found in ask("GET", f"{MAIL}/api/v1/search?{query}")["messages"]:
            text = ask("GET", f"{MAIL}/api/v1/message/{found['ID']}")["Text"]
            if token := re.search(r"verify-email\?token=(\S+)", text):
                return token[1]
        time.sleep(0.2)
    raise SystemExit("no email came")


def owner() -> str:
    who = {"email": f"fuzz-{secrets.token_hex(6)}@example.com", "password": secrets.token_hex(12)}
    ask("POST", f"{API}/auth/sign-up", who | {"name": "Mira Kowalski", "locale": "en"})
    ask("POST", f"{API}/auth/verify-email", {"token": link_for(who["email"])})
    return str(ask("POST", f"{API}/auth/sign-in", who)["token"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=300)
    seconds = parser.parse_args().seconds
    token = owner()
    organisation = ask("POST", f"{API}/organisations", {"name": "Fuzz"}, token)["id"]
    place = {"name": "Harbour", "address": "Kai 1"}
    site = ask("POST", f"{API}/organisations/{organisation}/sites", place, token)["id"]
    known = {"organisation_id": organisation, "site_id": site}
    contract = json.loads(CONTRACT.read_text())
    # With made-up ids, most requests would end at "not found".
    for operations in contract["paths"].values():
        for operation in operations.values():
            for one in operation.get("parameters", []):
                if one["in"] == "path" and one["name"] in known:
                    one["schema"] = {"const": known[one["name"]]}
    with tempfile.TemporaryDirectory() as folder:
        written = Path(folder) / "openapi.json"
        written.write_text(json.dumps(contract))
        done = subprocess.run(
            [
                *("uvx", SCHEMATHESIS, "run", str(written), "--url", API),
                *("--header", f"Authorization: Bearer {token}"),
                *("--header", f"X-Forwarded-For: {VISITOR}"),
                *("--checks", "not_a_server_error", "--continue-on-failure"),
                *(f"--exclude-operation-id={name}" for name in NOT_ASKED),
                *("--workers", "4", "--max-time", str(seconds), "--no-color"),
            ],
            cwd=folder,
            check=False,
        )
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
