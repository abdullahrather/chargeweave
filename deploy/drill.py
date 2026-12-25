"""Breaks a database on purpose and brings it back: `python3 drill.py`.

Simulated stations charge cars. Then the database is killed and its volume deleted. After
restore.sh, every row of every table has to be what it was at the last moment, and after another
one what it was at an earlier time. Needs Docker, uv, the image of the server with the tag `try`,
and the ports 8490 to 8492. Afterwards all of it is gone again.
"""

import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
API, STATIONS, MAIL = (f"127.0.0.1:{port}" for port in (8490, 8491, 8492))
EMAIL, PASSWORD = "mira@charging.example", secrets.token_urlsafe(16)
# All that writes. Without them the database stands still and can be compared.
WRITERS = ["server", "gateway", "balancer", "planner"]
SERVICES = [*WRITERS, "proxy", "mailpit", "log", "copy"]


def compose(*arguments: str) -> str:
    command = ["docker", "compose", *arguments]
    done = subprocess.run(command, cwd=HERE, check=True, stdout=subprocess.PIPE, text=True)
    return done.stdout


def ask(host: str, path: str, body: Any = None, token: str = "") -> Any:
    request = urllib.request.Request(f"http://{host}{path}")
    if body is not None:
        request.data = json.dumps(body).encode()
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=10) as answer:
        content = answer.read()
    return json.loads(content) if content else None


def wait_for(what: str, ready: Any, seconds: int = 90) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if ready():
                return
        except OSError, subprocess.CalledProcessError:
            pass
        time.sleep(0.5)
    sys.exit(f"{what}: not after {seconds} seconds")


def sql(query: str) -> str:
    psql = ["exec", "-T", "postgres", "psql", "-U", "chargeweave", "-XAtq", "-c", query]
    return compose(*psql).strip()


def moment() -> str:
    return sql("SELECT to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS.MS')")


def organisation() -> str:
    ask(
        API, "/auth/sign-up", {"email": EMAIL, "password": PASSWORD, "name": "Mira", "locale": "en"}
    )
    wait_for("the email", lambda: ask(MAIL, "/api/v1/messages")["messages"])
    mail = ask(MAIL, "/api/v1/messages")["messages"][0]["ID"]
    found = re.search(r"token=([\w-]+)", ask(MAIL, f"/api/v1/message/{mail}")["Text"])
    assert found
    ask(API, "/auth/verify-email", {"token": found[1]})
    token = ask(API, "/auth/sign-in", {"email": EMAIL, "password": PASSWORD})["token"]
    return str(ask(API, "/organisations", {"name": "Leinewind Laden"}, token)["id"])


def charge(organisation_id: str, seconds: int) -> None:
    city = [
        "uv",
        "run",
        "chargeweave-simulator",
        "city",
        organisation_id,
        "--seconds",
        str(seconds),
    ]
    subprocess.run(
        [*city, "--api", f"http://{API}", "--gateway", f"ws://{STATIONS}", "--meter", "5"],
        cwd=HERE.parent / "simulator",
        env={**os.environ, "CHARGEWEAVE_EMAIL": EMAIL, "CHARGEWEAVE_PASSWORD": PASSWORD},
        check=True,
    )


def everything() -> dict[str, str]:
    """How many rows each table has, and a fingerprint of all of them."""
    # Rate limits count for some minutes only, so PostgreSQL doesn't log them, and they start anew.
    logged = "relkind = 'r' AND relpersistence = 'p' AND relnamespace = 'public'::regnamespace"
    tables = sql(f"SELECT relname FROM pg_class WHERE {logged} ORDER BY 1").splitlines()
    each = " UNION ALL ".join(
        f"SELECT '{table}', count(*), md5(coalesce(string_agg(md5(t::text), '' ORDER BY md5(t::text)), '')) FROM {table} t"
        for table in tables
        # The copies themselves are noted there.
        if table != "backups"
    )
    return {
        name: f"{rows} rows, {fingerprint}"
        for name, rows, fingerprint in (line.split("|") for line in sql(each).splitlines())
    }


def stand_still() -> dict[str, str]:
    compose("stop", *WRITERS)
    return everything()


def compare(what: str, now: dict[str, str], want: dict[str, str]) -> None:
    wrong = {name for name in now.keys() | want.keys() if now.get(name) != want.get(name)}
    for name in sorted(wrong):
        print(f"  {name}: {now.get(name)}, not {want.get(name)}")
    if wrong:
        sys.exit(f"{what}: {len(wrong)} tables differ")
    told = {
        name: want[name].split()[0]
        for name in ("charging_sessions", "ledger_entries", "station_messages")
    }
    print(f"\n{what}: all {len(want)} tables are the same, {told}", flush=True)


def restore(*time_to: str) -> float:
    """Like restore.sh, but the writers stay out, so that nothing changes before the comparison."""
    began = time.monotonic()
    compose("stop")
    compose("run", "--rm", "-T", "--no-deps", "restore", *time_to)
    compose("up", "-d", "--wait", "postgres")
    return time.monotonic() - began


def age_two_copies() -> None:
    """Makes the first two old enough to be deleted, of which the newer one has to stay."""
    old = "cd /backups/*/copies && touch -d '2020-01-01 00:00' $(ls | head -2) && touch ../copy-wanted"
    compose("exec", "-T", "copy", "sh", "-c", old)
    compose("restart", "copy")


def copies() -> int:
    return int(sql("SELECT count(*) FROM backups"))


def drill() -> None:
    compose("up", "-d", *SERVICES)
    wait_for("the API", lambda: ask(API, "/healthz"))
    wait_for("the first copy", copies)
    before = copies()
    organisation_id = organisation()

    charge(organisation_id, 20)
    early = stand_still()
    then = moment()
    try:
        restore("2099-01-01 00:00:00")
    except subprocess.CalledProcessError:
        compose("up", "-d", "--wait", "postgres")
        compare("Nothing changes when there is nothing from that time", everything(), early)
    else:
        sys.exit("It restored a time that hasn't been")
    seconds = restore()
    compare(
        f"Put back over a database that is there, after {seconds:.0f} seconds", everything(), early
    )
    # The database may be some files of its log further before anybody fetches it.
    for _ in range(8):
        # An empty transaction, or going back to before this would still end up behind it.
        sql("SELECT pg_current_xact_id()")
        sql("SELECT pg_switch_wal()")
    compose("up", "-d", *SERVICES)
    wait_for("the API", lambda: ask(API, "/healthz"))
    wait_for("the second copy", lambda: copies() > before)
    charge(organisation_id, 10)
    late = stand_still()
    assert early != late

    print("Now the database is killed and deleted.", flush=True)
    compose("kill", "-s", "KILL", "postgres")
    compose("rm", "-sf", *SERVICES, "migrate", "postgres")
    subprocess.run(["docker", "volume", "rm", "chargeweave-live_postgres"], check=True)

    seconds = restore()
    compare(f"Back at the last moment, after {seconds:.0f} seconds", everything(), late)
    seconds = restore(then)
    compare(f"Back at {then}, after {seconds:.0f} seconds", everything(), early)

    compose("up", "-d", *SERVICES)
    wait_for("the API", lambda: ask(API, "/healthz"))
    # What was restored gets a copy of its own. The one from the beginning is in it already.
    wait_for("a new copy", lambda: copies() > before)
    charge(organisation_id, 10)
    late = stand_still()
    then = moment()

    # The second copy is from further on in the log than the third, because of the way back.
    age_two_copies()
    wait_for("the clean-up", lambda: "deleted copies" in compose("logs", "copy"))
    seconds = restore(then)
    compare(f"Back without the oldest copies, after {seconds:.0f} seconds", everything(), late)


def main() -> None:
    env = HERE / ".env"
    if env.exists():
        sys.exit("There is an .env here already, so this might be a real one.")
    with tempfile.TemporaryDirectory() as folder:
        env.write_text(
            f"DOMAIN=localhost\nVERSION=try\nOWNER_PASSWORD={secrets.token_hex(24)}\n"
            f"APP_PASSWORD={secrets.token_hex(24)}\nSMTP_HOST=mailpit\nSMTP_PORT=1025\n"
            f"COMPOSE_FILE=compose.yaml:backup.yaml:drill.yaml\nBACKUPS={folder}\n"
        )
        try:
            drill()
        except BaseException:
            print(compose("logs", "--tail", "20"))
            raise
        finally:
            compose("--profile", "restore", "down", "-v")
            # They belong to PostgreSQL's user.
            empty = ["docker", "run", "--rm", "-v", f"{folder}:/backups", "postgres:18-alpine"]
            subprocess.run([*empty, "find", "/backups", "-mindepth", "1", "-delete"], check=True)
            subprocess.run([*empty, "chown", str(os.getuid()), "/backups"], check=True)
            env.unlink()


if __name__ == "__main__":
    main()
