"""Row-level security itself, without the API's own checks in front of it."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from sqlalchemy import (
    ARRAY,
    UUID,
    Boolean,
    Connection,
    Engine,
    Text,
    bindparam,
    create_engine,
    text,
)
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from chargeweave.app import create_app
from chargeweave.config import Settings
from chargeweave.database import psycopg_url

from .conftest import Api

# Tables that belong to no organisation. Everything else has to be kept apart.
SHARED = {
    "users",
    "sessions",
    "email_tokens",
    "passkeys",
    "passkey_challenges",
    "rate_limits",
    "gateways",
    "backups",
    "exchange_prices",
    "provider_reading",
    "alembic_version",
}


@pytest.fixture
def app_db(database_url: str) -> Iterator[Connection]:
    """A connection with the server's own role."""
    engine = create_engine(psycopg_url(database_url))
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def tenant_tables(owner: Engine) -> dict[str, str]:
    """Every table that belongs to organisations, with the column that says to which."""
    with owner.connect() as db:
        names = set(db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")))
    return {n: "id" if n == "organisations" else "organisation_id" for n in names - SHARED}


def enter(db: Connection, organisation: str) -> None:
    db.execute(
        text("SELECT set_config('chargeweave.organisation_id', :id, true)"), {"id": organisation}
    )


def test_every_table_of_organisations_has_row_level_security(owner: Engine) -> None:
    with owner.connect() as db:
        secured = set(db.scalars(text("SELECT relname FROM pg_class WHERE relrowsecurity")))
    assert set(tenant_tables(owner)) == secured


def test_no_query_crosses_organisations(api: Api, owner: Engine, app_db: Connection) -> None:
    mira = api.account("mira@example.com")
    ours, theirs = api.organisation(mira, "Ours"), api.organisation(mira, "Theirs")
    for organisation in (ours, theirs):
        api.post(
            f"/organisations/{organisation}/invitations",
            202,
            mira,
            email="jonas@example.com",
            role="viewer",
        )
        base = f"/organisations/{organisation}"
        api.post(f"{base}/api-keys", 201, mira, name="Import", role="viewer", days=1)
        site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
        station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
        with owner.begin() as db:
            for insert in (
                "INSERT INTO logos (organisation_id, id, width, height, on_dark, image)"
                " VALUES (:organisation, uuidv7(), 1, 1, false, '')",
                "INSERT INTO own_roles (organisation_id, name, permissions)"
                " VALUES (:organisation, 'Night shift', '{}')",
                "INSERT INTO organisation_domains (organisation_id, domain, proof)"
                " VALUES (:organisation, 'one.example', 'x')",
                "INSERT INTO identity_providers"
                " (organisation_id, kind, issuer, client_id, client_secret)"
                " VALUES (:organisation, 'oidc', 'https://x.example', 'x', '')",
                "INSERT INTO identities (organisation_id, subject, user_id)"
                " SELECT organisation_id, 'x', user_id FROM memberships"
                " WHERE organisation_id = :organisation AND role = 'owner'",
                "INSERT INTO sso_sign_ins (state_hash, organisation_id, browser_hash, nonce,"
                " verifier, locale, expires_at)"
                " VALUES (uuid_send(uuidv7()), :organisation, '', 'x', 'x', 'en', now())",
                "INSERT INTO scim_tokens (organisation_id, token_hash, begins)"
                " VALUES (:organisation, uuid_send(uuidv7()), 'x')",
                "INSERT INTO scim_users (organisation_id, user_name, resource)"
                " VALUES (:organisation, 'x', '{}')",
                "INSERT INTO webhooks (organisation_id, url, secret, events)"
                " VALUES (:organisation, 'https://x.example', '', '{}')",
                "INSERT INTO webhook_deliveries (organisation_id, webhook_id, type, data)"
                " SELECT organisation_id, id, 'webhook.test', '{}' FROM webhooks"
                " WHERE organisation_id = :organisation",
                "INSERT INTO conversations (organisation_id, user_id, title, setup, messages)"
                " SELECT organisation_id, user_id, 'x', 'x', '[]' FROM memberships"
                " WHERE organisation_id = :organisation AND role = 'owner'",
                "INSERT INTO questions (organisation_id, conversation_id, question, answer,"
                " lookups, model, input_tokens, output_tokens, asked_at)"
                " SELECT organisation_id, id, 'x', 'x', '[]', 'x', 1, 1, now() FROM conversations"
                " WHERE organisation_id = :organisation",
                "INSERT INTO authorities (organisation_id, root, certificate, key)"
                " VALUES (:organisation, 'x', 'x', '')",
                "INSERT INTO contract_authorities (organisation_id, root, certificate, key)"
                " VALUES (:organisation, 'x', 'x', '')",
                "INSERT INTO station_certificates (organisation_id, station_id)"
                " VALUES (:organisation, :station)",
                "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
                " VALUES (:organisation, :station, 1, 1, 'available')",
                "INSERT INTO station_messages (organisation_id, station_id, from_station, content)"
                " VALUES (:organisation, :station, true, '[]')",
                "INSERT INTO charging_sessions"
                " (organisation_id, station_id, transaction_id, started_at)"
                " VALUES (:organisation, :station, '1', now())",
                "INSERT INTO meter_readings (organisation_id, session_id, at)"
                " SELECT organisation_id, id, now() FROM charging_sessions"
                " WHERE organisation_id = :organisation",
                "INSERT INTO charging_plans (organisation_id, session_id, planned_at, until,"
                " car_amps, car_phases, starts_at, quarters)"
                " SELECT organisation_id, id, now(), now(), 16, 'L1', now(), '{16}'"
                " FROM charging_sessions WHERE organisation_id = :organisation",
                "INSERT INTO power_reasons (organisation_id, session_id, at, reason, phases,"
                " cars, others) SELECT organisation_id, id, now(), 'station', 3, 0, 0"
                " FROM charging_sessions WHERE organisation_id = :organisation",
                "INSERT INTO return_orders (organisation_id, session_id, station_id, amps, watts,"
                " until, asked_at) SELECT organisation_id, id, station_id, 0, 0, now(), now()"
                " FROM charging_sessions WHERE organisation_id = :organisation",
                "INSERT INTO station_commands (organisation_id, station_id, command)"
                " VALUES (:organisation, :station, '{}')",
                "INSERT INTO reservations (id, organisation_id, station_id, evse, until)"
                " SELECT id, organisation_id, station_id, 1, now() FROM station_commands"
                " WHERE organisation_id = :organisation",
                "INSERT INTO cards (organisation_id, number, label)"
                " VALUES (:organisation, '04A1', 'Mira')",
                "INSERT INTO vehicles (organisation_id, name) VALUES (:organisation, 'Van 1')",
                "INSERT INTO bulk_commands (organisation_id, command) VALUES (:organisation, '{}')",
                "INSERT INTO firmware_campaigns (organisation_id, vendor, model, version, address,"
                " waves, wait_hours, most_failures)"
                " VALUES (:organisation, 'x', 'x', 'x', 'x', '{100}', 1, 1)",
                "INSERT INTO firmware_updates (organisation_id, campaign_id, station_id, place)"
                " SELECT organisation_id, id, :station, 0 FROM firmware_campaigns"
                " WHERE organisation_id = :organisation",
                "INSERT INTO model_settings (organisation_id, vendor, model, name, value)"
                " VALUES (:organisation, 'x', 'x', 'x', 'x')",
                "INSERT INTO station_settings"
                " (organisation_id, station_id, name, known, read_at)"
                " VALUES (:organisation, :station, 'x', false, now())",
                "INSERT INTO downtimes"
                " (organisation_id, station_id, evse, connector, state, began_at, ended_at)"
                " VALUES (:organisation, :station, 0, 0, 'offline', now(), now())",
                "INSERT INTO maintenance (organisation_id, site_id, begins_at, ends_at, reason)"
                " SELECT organisation_id, site_id, now(), now() + interval '1 hour', 'x'"
                " FROM stations WHERE id = :station",
                "INSERT INTO partners (organisation_id, name, state)"
                " VALUES (:organisation, 'x', 'ended')",
                "INSERT INTO roaming_objects (organisation_id, kind, id, body)"
                " VALUES (:organisation, 'tariff', uuidv7(), '{}')",
                "INSERT INTO partner_tokens (organisation_id, partner_id, country_code, party_id,"
                " type, uid, valid, whitelist, body, changed_at) SELECT organisation_id, id, 'DE',"
                " 'ABC', 'RFID', 'X', true, 'NEVER', '{}', now() FROM partners"
                " WHERE organisation_id = :organisation",
                "INSERT INTO partner_objects (organisation_id, partner_id, kind, country_code,"
                " party_id, id, body, changed_at) SELECT organisation_id, id, 'tariff', 'DE',"
                " 'ABC', 'x', '{}', now() FROM partners WHERE organisation_id = :organisation",
                "INSERT INTO partner_bills (organisation_id, partner, country_code, party_id,"
                " number, began_at, ended_at, kwh, currency, net, problems, body)"
                " VALUES (:organisation, 'x', 'DE', 'ABC', 'x', now(), now(), 1, 'EUR', 1, '{}',"
                " '{}')",
                "INSERT INTO partner_permissions (organisation_id, station_id, country_code,"
                " party_id, type, uid, contract_id, method, place)"
                " VALUES (:organisation, :station, 'DE', 'ABC', 'RFID', 'X', 'X', 'WHITELIST',"
                " '{}')",
                "INSERT INTO partner_commands (id, organisation_id, partner_id, country_code,"
                " party_id, response_url) SELECT commands.id, organisation_id, partners.id, 'DE',"
                " 'ABC', 'x' FROM partners JOIN station_commands AS commands"
                " USING (organisation_id) WHERE organisation_id = :organisation LIMIT 1",
                "INSERT INTO partner_orders (organisation_id, partner_id, command, answer_by)"
                " SELECT organisation_id, id, '{}', now() FROM partners"
                " WHERE organisation_id = :organisation",
                "INSERT INTO price_lists (organisation_id, name) VALUES (:organisation, 'Usual')",
                "INSERT INTO price_list_versions"
                " (organisation_id, price_list_id, valid_from, prices)"
                " SELECT organisation_id, id, now() + interval '1 day', '{}' FROM price_lists"
                " WHERE organisation_id = :organisation",
                "INSERT INTO session_costs (organisation_id, session_id, price_version_id,"
                " currency, total, tax, lines)"
                " SELECT sessions.organisation_id, sessions.id, versions.id, 'EUR', 0, 0, '[]'"
                " FROM charging_sessions AS sessions"
                " JOIN price_list_versions AS versions USING (organisation_id)"
                " WHERE organisation_id = :organisation",
                "WITH booked AS (INSERT INTO ledger_transactions (organisation_id, session_id,"
                " cost_id, charged_at, site_id, site, station, currency)"
                " VALUES (:organisation, uuidv7(), uuidv7(), now(), uuidv7(), 'x', 'x', 'EUR')"
                " RETURNING id) SELECT set_config('test.booked', id::text, true) FROM booked",
                "INSERT INTO ledger_entries (organisation_id, transaction_id, account, amount)"
                " SELECT :organisation, current_setting('test.booked')::uuid, account, amount"
                " FROM (VALUES ('drivers', 1), ('revenue', -1)) AS entries (account, amount)",
                "INSERT INTO payments (organisation_id, site_id, site, station_id, station, evse,"
                " currency, reserved, expires_at, token_hash) VALUES (:organisation, uuidv7(), 'x',"
                " uuidv7(), 'x', 1, 'EUR', 100, now(), uuid_send(uuidv7()))",
                "INSERT INTO provider_entries (id, organisation_id, payment_id, happened_at, kind,"
                " amount, fee) SELECT id, organisation_id, id, now(), 'charge', 100, 1"
                " FROM payments WHERE organisation_id = :organisation",
                "INSERT INTO payment_orders (organisation_id, payment_id, kind, amount)"
                " SELECT organisation_id, id, 'release', 100 FROM payments"
                " WHERE organisation_id = :organisation",
                "INSERT INTO agreements (organisation_id, site_id, name, address, percent, per_kwh,"
                " next_month) VALUES (:organisation, uuidv7(), 'x', 'x', 1, 0, '2099-01')",
                "INSERT INTO statements (organisation_id, site_id, site, month, currency, sessions,"
                " kwh, revenue, amount, content) VALUES (:organisation, uuidv7(), 'x', '2027-01',"
                " 'EUR', 1, 1, 1, 1, '{}')",
                "INSERT INTO invoice_details (organisation_id, name, address, tax_number, prefix)"
                " VALUES (:organisation, 'x', 'x', 'x', '')",
                "INSERT INTO invoices (organisation_id, number, payment_id, currency, total, tax,"
                " content) VALUES (:organisation, 'x', uuidv7(), 'EUR', 1, 0, '{}')",
                "INSERT INTO circuits (organisation_id, site_id, name, amps)"
                " SELECT organisation_id, id, 'Main', 63 FROM sites"
                " WHERE organisation_id = :organisation",
                "INSERT INTO building_readings (organisation_id, circuit_id, amps)"
                " SELECT organisation_id, id, '{1,2,3}' FROM circuits"
                " WHERE organisation_id = :organisation",
                "INSERT INTO batteries (organisation_id, circuit_id, kwh, kw)"
                " SELECT organisation_id, id, 10, 5 FROM circuits"
                " WHERE organisation_id = :organisation",
                "INSERT INTO charging_limits (organisation_id, station_id, evse, kind)"
                " VALUES (:organisation, :station, 1, 'fallback')",
                "INSERT INTO alarms (organisation_id, kind, site_id, since)"
                " SELECT organisation_id, 'offline', id, now() FROM sites"
                " WHERE organisation_id = :organisation",
                "INSERT INTO tickets (organisation_id, number, title, kind, priority, site_id)"
                " SELECT organisation_id, 1, 'x', 'repair', 'low', id FROM sites"
                " WHERE organisation_id = :organisation",
                "INSERT INTO investigations (organisation_id, alarm_id, report, messages, lookups,"
                " model, input_tokens, output_tokens)"
                " SELECT organisation_id, id, '{}', '[]', '[]', 'x', 1, 1 FROM alarms"
                " WHERE organisation_id = :organisation",
                "INSERT INTO ticket_entries (organisation_id, ticket_id)"
                " SELECT organisation_id, id FROM tickets WHERE organisation_id = :organisation",
                "INSERT INTO checklists (organisation_id, name, steps)"
                " VALUES (:organisation, 'x', '[]')",
                "INSERT INTO ticket_checklists (organisation_id, ticket_id, name)"
                " SELECT organisation_id, id, 'x' FROM tickets"
                " WHERE organisation_id = :organisation",
                "INSERT INTO ticket_steps"
                " (organisation_id, checklist_id, position, text, answer, required)"
                " SELECT organisation_id, id, 0, 'x', 'check', true FROM ticket_checklists"
                " WHERE organisation_id = :organisation",
                "INSERT INTO ticket_photos"
                " (organisation_id, id, ticket_id, width, height, image, small)"
                " SELECT organisation_id, uuidv7(), id, 1, 1, '', '' FROM tickets"
                " WHERE organisation_id = :organisation",
                "INSERT INTO parts (organisation_id, name) VALUES (:organisation, 'x')",
                "INSERT INTO part_places (organisation_id, name) VALUES (:organisation, 'x')",
                "INSERT INTO part_movements"
                " (organisation_id, id, kind, part_id, place_id, change)"
                " SELECT organisation_id, uuidv7(), 'arrived', parts.id, part_places.id, 1"
                " FROM parts JOIN part_places USING (organisation_id)"
                " WHERE organisation_id = :organisation",
            ):
                db.execute(text(insert), {"organisation": organisation, "station": station["id"]})
    for table, column in tenant_tables(owner).items():
        rows = text(f"SELECT DISTINCT {column}::text FROM {table}")
        with owner.connect() as db:
            assert set(db.scalars(rows)) == {ours, theirs}, f"{table} needs rows of both here"

        # Without an organisation there is nothing, in one there is only its own.
        with app_db.begin():
            assert list(app_db.scalars(rows)) == [], table
        with app_db.begin():
            enter(app_db, ours)
            if table in ("conversations", "questions"):
                # Not even others in the organisation see them.
                assert list(app_db.scalars(rows)) == [], table
                be_owner_of(app_db, owner, ours)
            assert list(app_db.scalars(rows)) == [ours], table

        for statement in (
            f"UPDATE {table} SET {column} = {column} WHERE {column} = '{theirs}'",
            f"DELETE FROM {table} WHERE {column} = '{theirs}'",
        ):
            transaction = app_db.begin()
            enter(app_db, ours)
            try:
                assert app_db.execute(text(statement)).rowcount == 0, statement
            except ProgrammingError as error:
                assert "permission denied" in str(error)
            transaction.rollback()


def be_owner_of(db: Connection, owner: Engine, organisation: str) -> None:
    with owner.connect() as everything:
        who = "SELECT user_id FROM memberships WHERE organisation_id = :id AND role = 'owner'"
        user = everything.scalar(text(who), {"id": organisation})
    db.execute(text("SELECT set_config('chargeweave.user_id', :id, true)"), {"id": str(user)})


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO organisations (id, name) VALUES (:theirs, 'x')",
        "INSERT INTO memberships (organisation_id, user_id, role)"
        " SELECT :theirs, id, 'owner' FROM users",
        "INSERT INTO invitations (organisation_id, email, role, token_hash, expires_at)"
        " VALUES (:theirs, 'x', 'owner', 'x', now())",
        "INSERT INTO audit_log (organisation_id, action, details) VALUES (:theirs, 'x', '{}')",
        "UPDATE memberships SET organisation_id = :theirs",
        "INSERT INTO sites (organisation_id, name, address) VALUES (:theirs, 'x', '')",
        "INSERT INTO stations (organisation_id, site_id, name, identity, password_hash)"
        " VALUES (:theirs, uuidv7(), 'x', 'x', '')",
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
        " VALUES (:theirs, uuidv7(), 1, 1, 'available')",
        "INSERT INTO station_messages (organisation_id, station_id, from_station, content)"
        " VALUES (:theirs, uuidv7(), true, '[]')",
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, started_at)"
        " VALUES (:theirs, uuidv7(), '1', now())",
        "INSERT INTO station_commands (organisation_id, station_id, command)"
        " VALUES (:theirs, uuidv7(), '{}')",
        "INSERT INTO cards (organisation_id, number, label) VALUES (:theirs, 'x', 'x')",
        "INSERT INTO bulk_commands (organisation_id, command) VALUES (:theirs, '{}')",
        "INSERT INTO firmware_campaigns (organisation_id, vendor, model, version, address,"
        " waves, wait_hours, most_failures) VALUES (:theirs, 'x', 'x', 'x', 'x', '{100}', 1, 1)",
        "INSERT INTO firmware_updates (organisation_id, campaign_id, station_id, place)"
        " VALUES (:theirs, uuidv7(), uuidv7(), 0)",
        "INSERT INTO model_settings (organisation_id, vendor, model, name, value)"
        " VALUES (:theirs, 'x', 'x', 'x', 'x')",
        "INSERT INTO station_settings (organisation_id, station_id, name, known, read_at)"
        " VALUES (:theirs, uuidv7(), 'x', false, now())",
        "INSERT INTO maintenance (organisation_id, site_id, begins_at, ends_at, reason)"
        " VALUES (:theirs, uuidv7(), now(), now() + interval '1 hour', 'x')",
        "INSERT INTO partners (organisation_id, name, state) VALUES (:theirs, 'x', 'ended')",
        "INSERT INTO roaming_objects (organisation_id, kind, id, body)"
        " VALUES (:theirs, 'tariff', uuidv7(), '{}')",
        "INSERT INTO partner_tokens (organisation_id, partner_id, country_code, party_id, type,"
        " uid, valid, whitelist, body, changed_at)"
        " VALUES (:theirs, uuidv7(), 'DE', 'ABC', 'RFID', 'X', true, 'NEVER', '{}', now())",
        "INSERT INTO partner_objects (organisation_id, partner_id, kind, country_code, party_id,"
        " id, body, changed_at)"
        " VALUES (:theirs, uuidv7(), 'tariff', 'DE', 'ABC', 'x', '{}', now())",
        "INSERT INTO partner_bills (organisation_id, partner, country_code, party_id, number,"
        " began_at, ended_at, kwh, currency, net, problems, body)"
        " VALUES (:theirs, 'x', 'DE', 'ABC', 'x', now(), now(), 1, 'EUR', 1, '{}', '{}')",
        "INSERT INTO partner_permissions (organisation_id, station_id, country_code, party_id,"
        " type, uid, contract_id, method, place)"
        " VALUES (:theirs, uuidv7(), 'DE', 'ABC', 'RFID', 'X', 'X', 'WHITELIST', '{}')",
        "INSERT INTO partner_commands (id, organisation_id, partner_id, country_code, party_id,"
        " response_url) VALUES (uuidv7(), :theirs, uuidv7(), 'DE', 'ABC', 'x')",
        "INSERT INTO partner_orders (organisation_id, partner_id, command, answer_by)"
        " VALUES (:theirs, uuidv7(), '{}', now())",
        "INSERT INTO price_lists (organisation_id, name) VALUES (:theirs, 'x')",
        "INSERT INTO price_list_versions (organisation_id, price_list_id, valid_from, prices)"
        " VALUES (:theirs, uuidv7(), now(), '{}')",
        "INSERT INTO session_costs (organisation_id, session_id, price_version_id, currency,"
        " total, tax, lines) VALUES (:theirs, uuidv7(), uuidv7(), 'EUR', 0, 0, '[]')",
        "INSERT INTO ledger_transactions (organisation_id, session_id, cost_id, charged_at,"
        " site_id, site, station, currency)"
        " VALUES (:theirs, uuidv7(), uuidv7(), now(), uuidv7(), 'x', 'x', 'EUR')",
        "INSERT INTO payments (organisation_id, site_id, site, station_id, station, evse, currency,"
        " reserved, expires_at, token_hash)"
        " VALUES (:theirs, uuidv7(), 'x', uuidv7(), 'x', 1, 'EUR', 1, now(), 'x')",
        "INSERT INTO payment_orders (organisation_id, payment_id, kind, amount)"
        " VALUES (:theirs, uuidv7(), 'release', 1)",
        "INSERT INTO agreements (organisation_id, site_id, name, address, percent, per_kwh,"
        " next_month) VALUES (:theirs, uuidv7(), 'x', 'x', 1, 0, '2099-01')",
        "INSERT INTO statements (organisation_id, site_id, site, month, currency, sessions, kwh,"
        " revenue, amount, content) VALUES (:theirs, uuidv7(), 'x', '2027-01', 'EUR', 1, 1, 1, 1,"
        " '{}')",
        "INSERT INTO invoice_details (organisation_id, name, address, tax_number, prefix)"
        " VALUES (:theirs, 'x', 'x', 'x', '')",
        "INSERT INTO invoices (organisation_id, number, payment_id, currency, total, tax, content)"
        " VALUES (:theirs, 'x', uuidv7(), 'EUR', 1, 0, '{}')",
        "INSERT INTO circuits (organisation_id, site_id, name, amps)"
        " VALUES (:theirs, uuidv7(), 'x', 1)",
        "INSERT INTO building_readings (organisation_id, circuit_id, amps)"
        " VALUES (:theirs, uuidv7(), '{1,2,3}')",
        "INSERT INTO batteries (organisation_id, circuit_id, kwh, kw)"
        " VALUES (:theirs, uuidv7(), 1, 1)",
        "INSERT INTO charging_limits (organisation_id, station_id, evse, kind)"
        " VALUES (:theirs, uuidv7(), 1, 'fallback')",
        "INSERT INTO alarms (organisation_id, kind, site_id, since)"
        " VALUES (:theirs, 'fault', uuidv7(), now())",
        "INSERT INTO tickets (organisation_id, number, title, kind, priority, site_id)"
        " VALUES (:theirs, 1, 'x', 'repair', 'low', uuidv7())",
        "INSERT INTO ticket_entries (organisation_id, ticket_id) VALUES (:theirs, uuidv7())",
        "INSERT INTO checklists (organisation_id, name, steps) VALUES (:theirs, 'x', '[]')",
        "INSERT INTO ticket_checklists (organisation_id, ticket_id, name)"
        " VALUES (:theirs, uuidv7(), 'x')",
        "INSERT INTO ticket_steps"
        " (organisation_id, checklist_id, position, text, answer, required)"
        " VALUES (:theirs, uuidv7(), 0, 'x', 'check', true)",
        "INSERT INTO ticket_photos"
        " (organisation_id, id, ticket_id, width, height, image, small)"
        " VALUES (:theirs, uuidv7(), uuidv7(), 1, 1, '', '')",
        "INSERT INTO parts (organisation_id, name) VALUES (:theirs, 'x')",
        "INSERT INTO part_places (organisation_id, name) VALUES (:theirs, 'x')",
        "INSERT INTO part_movements (organisation_id, id, kind, part_id, place_id, change)"
        " VALUES (:theirs, uuidv7(), 'arrived', uuidv7(), uuidv7(), 1)",
        "INSERT INTO meter_readings (organisation_id, session_id, at)"
        " VALUES (:theirs, uuidv7(), now())",
    ],
)
def test_nothing_can_be_written_into_another_organisation(
    api: Api, app_db: Connection, statement: str
) -> None:
    mira = api.account("mira@example.com")
    ours = api.organisation(mira)
    with app_db.begin():
        enter(app_db, ours)
        with pytest.raises(DBAPIError, match="row-level security"):
            app_db.execute(text(statement), {"theirs": uuid4()})


def test_messages_are_saved_only_for_the_connection_of_a_station(
    api: Api, owner: Engine, app_db: Connection
) -> None:
    mira = api.account("mira@example.com")
    stations = {}
    for organisation in (api.organisation(mira), api.organisation(mira)):
        base = f"/organisations/{organisation}"
        site = api.post(f"{base}/sites", 201, mira, name="Harbour", address="Kiel")["id"]
        station = api.post(f"{base}/sites/{site}/stations", 201, mira, name="One", identity="CW-1")
        stations[organisation] = (station["id"], str(uuid4()))
    with owner.begin() as db:
        for station_id, connection in stations.values():
            db.execute(
                text("UPDATE stations SET connection_id = :connection WHERE id = :station"),
                {"connection": connection, "station": station_id},
            )
    [(ours, (one, first)), (theirs, (two, second))] = stations.items()
    entries = [
        (ours, one, first, True, "1"),
        (theirs, two, second, False, "2"),
        (ours, one, first, True, None),
        (ours, one, first, False, "3"),
        (theirs, one, first, True, "another organisation"),
        (ours, one, second, True, "another connection"),
        (ours, str(uuid4()), first, True, "no station"),
    ]
    call = text("SELECT * FROM save_station_messages(:o, :s, :c, :f, :m)").bindparams(
        *(bindparam(name, type_=ARRAY(UUID)) for name in "osc"),
        bindparam("f", type_=ARRAY(Boolean)),
        bindparam("m", type_=ARRAY(Text)),
    )
    with app_db.begin():
        rows = app_db.execute(
            call, dict(zip("oscfm", map(list, zip(*entries, strict=True)), strict=True))
        )
        assert {(str(row.station_id), str(row.connection_id)) for row in rows} == {
            (one, first),
            (two, second),
        }
    with owner.connect() as db:
        saved = db.scalars(text("SELECT content FROM station_messages ORDER BY id"))
        assert list(saved) == ["1", "2", "3"]
        seen = text("SELECT id::text FROM stations WHERE last_seen_at IS NOT NULL")
        assert list(db.scalars(seen)) == [one]


def test_a_station_can_not_be_at_the_site_of_another_organisation(
    api: Api, app_db: Connection
) -> None:
    mira = api.account("mira@example.com")
    ours, theirs = api.organisation(mira), api.organisation(mira)
    site = api.post(f"/organisations/{theirs}/sites", 201, mira, name="Pier", address="Kiel")["id"]
    with app_db.begin():
        enter(app_db, ours)
        with pytest.raises(IntegrityError, match="foreign key"):
            app_db.execute(
                text(
                    "INSERT INTO stations (organisation_id, site_id, name, identity, password_hash)"
                    " VALUES (:ours, :site, 'x', 'x', '')"
                ),
                {"ours": ours, "site": site},
            )


def test_the_audit_log_can_not_be_changed(api: Api, app_db: Connection) -> None:
    ours = api.organisation(api.account("mira@example.com"))
    for statement in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log"):
        with app_db.begin():
            enter(app_db, ours)
            with pytest.raises(ProgrammingError, match="permission denied"):
                app_db.execute(text(statement))


def test_what_stations_reported_can_only_be_read(api: Api, app_db: Connection) -> None:
    ours = api.organisation(api.account("mira@example.com"))
    for statement in (
        "UPDATE downtimes SET ended_at = began_at",
        "DELETE FROM downtimes",
        "INSERT INTO downtimes (organisation_id, station_id, evse, connector, state, began_at)"
        " VALUES (uuidv7(), uuidv7(), 0, 0, 'offline', now())",
        "SELECT note_state(uuidv7(), uuidv7(), 1, 1, 'available', NULL)",
    ):
        with pytest.raises(ProgrammingError, match="permission denied"), app_db.begin():
            enter(app_db, ours)
            app_db.execute(text(statement))


@pytest.mark.parametrize(
    ("table", "column"),
    [("invoices", "currency"), ("statements", "currency"), ("part_movements", "note")],
)
def test_what_was_issued_or_moved_can_not_be_changed_or_deleted(
    api: Api, app_db: Connection, table: str, column: str
) -> None:
    ours = api.organisation(api.account("mira@example.com"))
    for statement in (f"UPDATE {table} SET {column} = 'x'", f"DELETE FROM {table}"):
        with pytest.raises(ProgrammingError, match="permission denied"), app_db.begin():
            enter(app_db, ours)
            app_db.execute(text(statement))


def test_prices_that_counted_can_not_be_changed_or_deleted(api: Api, app_db: Connection) -> None:
    mira = api.account("mira@example.com")
    ours = api.organisation(mira)
    prices = {"currency": "EUR", "tax_percent": 19, "parts": []}
    api.post(f"/organisations/{ours}/price-lists", 201, mira, name="Usual", prices=prices)
    with app_db.begin():
        enter(app_db, ours)
        assert app_db.execute(text("DELETE FROM price_list_versions")).rowcount == 0
        with pytest.raises(ProgrammingError, match="permission denied"):
            app_db.execute(text("UPDATE price_list_versions SET prices = '{}'"))


def test_the_server_does_not_start_as_a_role_that_sees_everything(owner: Engine) -> None:
    url = owner.url.set(drivername="postgresql").render_as_string(hide_password=False)
    app = create_app(Settings(database_url=PostgresDsn(url)))
    with pytest.raises(RuntimeError, match="chargeweave_app"), TestClient(app):
        pass


def test_functions_with_the_owners_rights(owner: Engine) -> None:
    """They get past row-level security, so nobody else may run them, or have them find something
    else under the names in them."""
    with owner.connect() as db:
        found = db.execute(
            text("""
                SELECT p.oid::regprocedure::text AS name,
                    has_function_privilege('public', p.oid, 'EXECUTE') AS for_everybody,
                    coalesce(array_to_string(p.proconfig, ' '), '') AS config
                FROM pg_proc p WHERE p.prosecdef AND p.pronamespace = 'public'::regnamespace
            """)
        ).all()
    assert len(found) > 40
    assert [one.name for one in found if one.for_everybody] == []
    assert [one.name for one in found if "search_path=pg_catalog" not in one.config] == []
