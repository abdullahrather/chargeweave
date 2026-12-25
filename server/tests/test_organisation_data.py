"""Taking everything along, and deleting an organisation."""

import io
import json
import zipfile

import pytest
from sqlalchemy import Engine, text

from chargeweave import organisation_data
from chargeweave.background import clean_up

from .conftest import Api
from .test_costs import bill
from .test_guests import Visit, visit
from .test_invoices import describe
from .test_isolation import tenant_tables
from .test_organisations import join, things
from .test_recorder import bench

__all__ = ["bench", "visit"]

MIRA, JONAS = "mira@example.com", "jonas@example.com"
# What businesses have to be able to show for years.
BOOKS = {
    "organisations",
    "ledger_transactions",
    "ledger_entries",
    "statements",
    "payments",
    "payment_orders",
    "provider_entries",
    "invoices",
    "invoice_details",
    "logos",
}


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira, 'Nordlicht')}"


def run(owner: Engine, *statements: str) -> None:
    with owner.begin() as db:
        for statement in statements:
            db.execute(text(statement))


def rows(owner: Engine, base: str) -> dict[str, int]:
    """How many rows each table has of the organisation, if any."""
    with owner.connect() as db:
        counted = {
            table: db.scalar(
                text(f"SELECT count(*) FROM {table} WHERE {column} = :id"),
                {"id": base.split("/")[-1]},
            )
            for table, column in tenant_tables(owner).items()
        }
    return {table: count for table, count in counted.items() if count}


def test_an_organisation_takes_everything_along(
    api: Api, owner: Engine, mira: str, base: str
) -> None:
    jonas = join(api, mira, base, JONAS, "operator")
    things(api, owner, mira, base, JONAS)
    other = f"/organisations/{api.organisation(jonas, 'Südwind')}"
    api.post(f"{other}/sites", 201, jonas, name="Elsewhere", address="Kai 1")
    api.organisation(mira, "Westwind")

    assert api.call("GET", f"{base}/export", token=jonas)[0] == 403
    status, content = api.call("GET", f"{base}/export", token=mira)
    assert status == 200
    archive = zipfile.ZipFile(io.BytesIO(content))
    assert archive.testzip() is None
    data = {
        name.removeprefix("data/").removesuffix(".jsonl"): [
            json.loads(line) for line in archive.read(name).decode().splitlines()
        ]
        for name in archive.namelist()
        if name.startswith("data/")
    }
    there = {table: count for table, count in rows(owner, base).items() if table != "organisations"}
    assert {table: len(data[table]) for table in there} == there
    assert [one["name"] for one in data["organisation"]] == ["Nordlicht"]
    assert {(one["email"], one["member"]) for one in data["people"]} == {
        (MIRA, True),
        (JONAS, True),
        (None, True),  # The API key.
    }
    assert "Westwind" not in str(data)
    assert "Elsewhere" not in str(data)
    [photo] = data["ticket_photos"]
    assert archive.read(f"photos/{photo['id']}.jpg").startswith(b"\xff\xd8")
    assert "Nordlicht" in archive.read("READ ME.txt").decode()


def test_no_secret_is_exported() -> None:
    names = {
        f"{table.name}.{column.name}"
        for table in organisation_data.tables()
        for column in organisation_data.shown(table)
    }
    words = ("token", "secret", "key", "hash", "password", "nonce", "verifier", "phone")
    assert {name for name in names if any(word in name.split(".")[1] for word in words)} == {
        # How many the AI model has read and written, and when partners' cards are fetched.
        "investigations.input_tokens",
        "investigations.output_tokens",
        "partners.tokens_at",
        # Whether a guest's phone was told, not where it is.
        "payments.phone_told",
    }


def test_deleting_an_organisation(api: Api, owner: Engine, mira: str, base: str) -> None:
    jonas = join(api, mira, base, JONAS, "operator")
    ids = things(api, owner, mira, base, JONAS)
    key = api.post(f"{base}/api-keys", 201, mira, name="Accounting", role="viewer", days=30)
    other = f"/organisations/{api.organisation(jonas, 'Südwind')}"
    before = rows(owner, other)

    def refused(status: int, code: str, token: str = mira) -> None:
        answer = api.call("DELETE", base, token=token)
        assert (answer[0], answer[1]["code"]) == (status, code)

    refused(403, "forbidden", jonas)
    refused(409, "partners_connected")
    run(
        owner,
        "UPDATE partners SET state = 'ended', token_hash = NULL, their_token = NULL",
        "UPDATE sessions SET confirmed_at = now() - interval '11 minutes'",
    )
    refused(403, "confirm_first")
    api.post("/me/confirm", 204, mira, password="long enough pw")
    # A guest is still charging.
    payment = """
        INSERT INTO payments (organisation_id, site_id, site, station_id, station, evse, currency,
            reserved, expires_at, state, token_hash, look_at)
        SELECT organisation_id, site_id, 'Harbour', id, 'One', 1, 'EUR', 6000, now(), 'reserved',
            '\\x00', now()
        FROM stations
    """
    run(owner, payment)
    refused(409, "payments_open")
    run(owner, "UPDATE payments SET state = 'released', look_at = NULL")

    assert api.call("DELETE", base, token=mira) == (204, None)
    assert api.call("GET", base, token=mira)[0] == 404
    assert api.call("GET", base, token=key["key"])[0] == 401
    mail = api.outbox.sent[-1]
    assert (mail.to, mail.subject) == (MIRA, "Nordlicht is deleted")
    left = rows(owner, base)
    assert left == {"organisations": 1, "statements": 1, "invoices": 1}
    assert ids["invoice_id"]
    # Nothing of others went along, and the people can go on.
    assert rows(owner, other) == before
    assert (api.me(mira), api.me(jonas)) == (200, 200)
    with owner.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM users WHERE email IS NULL")) == 0

    # The books go when nobody has to show them any more.
    ten_years = "UPDATE organisations SET deleted_at = date_trunc('year', now()) - interval"
    run(owner, f"{ten_years} '10 years' WHERE deleted_at IS NOT NULL")
    api.in_server(clean_up)
    assert rows(owner, base) == left
    run(owner, f"{ten_years} '10 years 1 day' WHERE deleted_at IS NOT NULL")
    api.in_server(clean_up)
    assert rows(owner, base) == {}
    assert rows(owner, other) == before


def test_without_books_nothing_stays(api: Api, owner: Engine, mira: str, base: str) -> None:
    api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kai 1")
    assert api.call("DELETE", base, token=mira)[0] == 204
    assert rows(owner, base) == {}


def test_what_stays_is_only_books(owner: Engine) -> None:
    """Whoever adds a table decides here whether it survives the organisation."""
    with owner.connect() as db:
        pointing = db.scalars(
            text("""
                WITH RECURSIVE gone (name) AS (
                    SELECT unnest(ARRAY['stations', 'circuits', 'sites'])::regclass::oid
                    UNION
                    SELECT conrelid FROM pg_constraint
                    WHERE contype = 'f' AND confrelid = 'organisations'::regclass
                        AND conrelid::regclass::text <> ALL (:books)
                    UNION
                    SELECT conrelid FROM pg_constraint JOIN gone ON confrelid = gone.name
                    WHERE contype = 'f' AND confdeltype = 'c'
                )
                SELECT name::regclass::text FROM gone
            """),
            {"books": list(BOOKS)},
        )
        # Sign-ins through its provider end with it.
        assert set(pointing) - {"sessions"} == tenant_tables(owner).keys() - BOOKS


def test_a_guest_still_gets_the_invoice(visit: Visit) -> None:
    describe(visit.bench)
    token = visit.pay()
    visit.work()
    visit.begin()
    visit.news(-9, 11_000, 1, ended=True)
    path = f"/organisations/{visit.bench.organisation}"
    status, problem = visit.api.call("DELETE", path, token=visit.bench.token)
    assert (status, problem["code"]) == (409, "payments_open")
    bill(visit.bench)
    visit.work()
    before = visit.look(token)

    assert visit.api.call("DELETE", path, token=visit.bench.token)[0] == 204
    left = rows(visit.bench.owner, path)
    assert left.keys() <= BOOKS
    assert {"ledger_entries", "payments", "invoices", "invoice_details"} <= left.keys()
    found = visit.look(token)
    gone = {"session": None, "address": None, "code": None}
    assert found == before | gone
    [invoice] = found["invoices"]
    pdf = f"/guests/payments/{token}/invoices/{invoice['id']}"
    assert visit.api.call("GET", pdf)[0] == 200
    # And it isn't on the map or at the station any more.
    assert visit.api.call("GET", f"/guests/points/{visit.code}/1")[0] == 404
