"""What people get to see of themselves, and what is forgotten when."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

from chargeweave.background import clean_up

from .conftest import Api
from .test_organisations import join, members

MIRA, JONAS = "mira@example.com", "jonas@example.com"


@pytest.fixture
def mira(api: Api) -> str:
    return api.account(MIRA)


@pytest.fixture
def base(api: Api, mira: str) -> str:
    return f"/organisations/{api.organisation(mira, 'Nordlicht')}"


def one(owner: Engine, query: str, **values: Any) -> Any:
    with owner.begin() as db:
        return db.execute(text(query), values).one()


def run(owner: Engine, *statements: str) -> None:
    with owner.begin() as db:
        for statement in statements:
            db.execute(text(statement))


def test_a_copy_of_everything_about_a_person(api: Api, mira: str, base: str) -> None:
    jonas = join(api, mira, base, JONAS, "technician")
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kai 1", country="DE")
    ticket = api.post(f"{base}/tickets", 201, jonas, title="Broken plug", site_id=site["id"])
    api.call("PATCH", f"{base}/tickets/{ticket['id']}", {"note": "It smells burnt."}, jonas)
    api.call("PATCH", f"{base}/tickets/{ticket['id']}", {"note": "Don't touch it."}, mira)

    status, copy = api.call("GET", "/me/copy", token=jonas)
    assert status == 200
    assert (copy["account"]["email"], copy["account"]["locale"]) == (JONAS, "en")
    assert len(copy["sign_ins"]) == 1
    [there] = copy["organisations"]
    assert (there["name"], there["role"]) == ("Nordlicht", "technician")
    assert [did["action"] for did in there["did"]] == ["member.joined"]
    [note] = there["notes"]
    assert (note["ticket"], note["note"]) == (ticket["number"], "It smells burnt.")
    # Nothing that would let anybody in, and nothing about others.
    assert not any(word in str(copy) for word in ("hash", "Don't touch it", MIRA))


def test_deleting_an_account(api: Api, owner: Engine, mira: str, base: str) -> None:
    jonas = join(api, mira, base, JONAS, "technician")
    other = f"/organisations/{api.organisation(jonas, 'Südwind')}"
    api.post(f"{base}/invitations", 202, mira, email="lena@example.com", role="viewer")
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kai 1", country="DE")
    ticket = api.post(f"{base}/tickets", 201, jonas, title="Broken plug", site_id=site["id"])
    api.call("PATCH", f"{base}/tickets/{ticket['id']}", {"note": "It smells burnt."}, jonas)

    # Nobody could manage the other organisation any more.
    status, problem = api.call("DELETE", "/me", token=jonas)
    assert (status, problem["code"]) == (409, "last_owner")
    assert set(members(api, mira, base)) == {MIRA, JONAS}
    join(api, jonas, other, "noah@example.com", "owner")
    # An invitation that nobody has accepted names the person too.
    third = f"/organisations/{api.organisation(mira, 'Westwind')}"
    api.post(f"{third}/invitations", 202, mira, email=JONAS, role="viewer")

    assert api.call("DELETE", "/me", token=jonas)[0] == 204
    assert api.me(jonas) == 401
    api.post("/auth/sign-in", 401, email=JONAS, password="long enough pw")
    mail = api.outbox.sent[-1]
    assert (mail.to, mail.subject) == (JONAS, "Your Chargeweave account is deleted")
    assert set(members(api, mira, base)) == {MIRA}
    assert api.call("GET", f"{third}/invitations", token=mira) == (200, [])

    # What they did stays, without their name.
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert [(e["action"], e["actor"], e["details"]) for e in log if not e["actor"]] == [
        ("member.deleted_account", None, {}),
        ("member.joined", None, {"role": "technician"}),
    ]
    assert "lena@example.com" in str(log)
    entries = api.call("GET", f"{base}/tickets/{ticket['id']}", token=mira)[1]["entries"]
    assert [e["by"] for e in entries if e["note"]] == [None]
    with owner.connect() as db:
        tables = db.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).all()
        for table in tables:
            left = db.scalar(text(f"SELECT count(*) FROM {table} t WHERE t::text LIKE '%{JONAS}%'"))
            assert left == 0, table

    # The address is free again.
    assert api.account(JONAS)


def test_deleting_an_account_needs_a_recent_proof(api: Api, owner: Engine, mira: str) -> None:
    run(owner, "UPDATE sessions SET confirmed_at = now() - interval '11 minutes'")
    status, problem = api.call("DELETE", "/me", token=mira)
    assert (status, problem["code"]) == (403, "confirm_first")
    api.post("/me/confirm", 204, mira, password="long enough pw")
    assert api.call("DELETE", "/me", token=mira)[0] == 204


def test_how_long_an_organisation_remembers_drivers(
    api: Api, owner: Engine, mira: str, base: str
) -> None:
    assert api.call("GET", base, token=mira)[1]["forget_drivers_after"] == 24
    site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kai 1", country="DE")
    api.post(f"{base}/sites/{site['id']}/stations", 201, mira, name="Bay 1", identity="bay-1")
    run(
        owner,
        """
        INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, card_number,
            started_at, ended_at)
        SELECT organisation_id, id, months, 'CARD', now() - make_interval(months => months),
            CASE WHEN months <> 30 THEN now() - make_interval(months => months) END
        FROM stations, unnest(ARRAY[2, 11, 25, 30]) AS months
        """,
    )

    def known() -> list[str]:
        with owner.connect() as db:
            query = "SELECT transaction_id FROM charging_sessions WHERE card_number IS NOT NULL"
            return sorted(db.scalars(text(query)))

    api.in_server(clean_up)
    # The oldest one is still going on.
    assert known() == ["11", "2", "30"]
    changed = api.call("PATCH", base, {"forget_drivers_after": None}, mira)[1]
    assert changed["forget_drivers_after"] is None
    api.in_server(clean_up)
    assert known() == ["11", "2", "30"]
    # What is left out stays as it is.
    assert api.call("PATCH", base, {"name": "Nord"}, mira)[1]["forget_drivers_after"] is None
    assert api.call("PATCH", base, {"forget_drivers_after": 0}, mira)[0] == 422
    api.call("PATCH", base, {"forget_drivers_after": 6}, mira)
    api.in_server(clean_up)
    assert known() == ["2", "30"]
    log = api.call("GET", f"{base}/audit-log", token=mira)[1]
    assert ("drivers.forgotten", {"months": "6"}) in [(e["action"], e["details"]) for e in log]


def test_what_is_too_old_goes(api: Api, owner: Engine, mira: str, base: str) -> None:
    organisation = base.split("/")[-1]
    first_that_stays = "date_trunc('year', now()) - interval '10 years'"
    payment = """
        INSERT INTO payments (organisation_id, created_at, site_id, site, station_id, station, evse,
            currency, reserved, expires_at, state, captured, token_hash, phone, session_id)
        VALUES (:organisation, {at}, uuidv7(), 'Harbour', uuidv7(), 'Bay 1', 1, 'EUR', 6000, now(),
            '{state}', {captured}, sha256('{name}'), 'phone', NULL) RETURNING id
    """
    invoice = """
        INSERT INTO invoices (organisation_id, number, payment_id, cancels, issued_at, currency,
            total, tax, content)
        VALUES (:organisation, '{number}', :payment, :cancels, {at}, 'EUR', {total}, 0, '{{}}')
        RETURNING id
    """
    ids = {}
    for name, at, state, captured in (
        ("unpaid", "now() - interval '91 days'", "expired", 0),
        ("unpaid lately", "now() - interval '89 days'", "released", 0),
        ("still reserved", "now() - interval '91 days'", "reserved", 0),
        ("paid", "now() - interval '91 days'", "captured", 500),
        ("old", f"{first_that_stays} - interval '1 day'", "captured", 500),
        ("old, cancelled later", f"{first_that_stays} - interval '1 day'", "captured", 500),
        ("not that old", first_that_stays, "captured", 500),
    ):
        ids[name] = one(
            owner,
            payment.format(at=at, state=state, captured=captured, name=name),
            organisation=organisation,
        ).id
        if captured:
            made = one(
                owner,
                invoice.format(number=name, at=at, total=500),
                organisation=organisation,
                payment=ids[name],
                cancels=None,
            )
            if name == "old, cancelled later":
                one(
                    owner,
                    invoice.format(number="cancellation", at=first_that_stays, total=-500),
                    organisation=organisation,
                    payment=ids[name],
                    cancels=made.id,
                )
    run(
        owner,
        """
        INSERT INTO audit_log (organisation_id, action, details, created_at)
        SELECT id, 'member.left', '{}', now() - interval '1 day' * days
        FROM organisations, unnest(ARRAY[1094, 1097]) AS days
        """,
    )

    api.in_server(clean_up)
    with owner.connect() as db:
        left = {row.id: row.phone for row in db.execute(text("SELECT id, phone FROM payments"))}
        invoices = set(db.scalars(text("SELECT number FROM invoices")))
        logged = db.scalar(text("SELECT count(*) FROM audit_log WHERE action = 'member.left'"))
    assert {name for name, id_ in ids.items() if id_ in left} == ids.keys() - {"unpaid", "old"}
    assert not any(left.values())
    assert invoices == {"paid", "old, cancelled later", "cancellation", "not that old"}
    assert logged == 1
