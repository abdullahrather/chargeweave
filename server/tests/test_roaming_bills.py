"""What partners see of the sessions of their drivers, and the bills that they get."""

import base64
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from sqlalchemy import text

from chargeweave.prices import MARKET
from chargeweave.pricing import Part, PartKind, Piece, Prices, Times, cost
from chargeweave.roaming.outside import PartnerError
from chargeweave.roaming.pushing import Pusher
from chargeweave.roaming.shown import DIMENSIONS, periods

from .test_costs import PRICES, add_prices, bill, end, news, start
from .test_recorder import Bench, at, bench
from .test_roaming_shown import times

__all__ = ["bench"]

KINDS: list[PartKind] = ["energy", "charging", "idle"]


@given(
    st.lists(st.tuples(st.sampled_from(KINDS), st.integers(0, 90), times()), max_size=5),
    st.lists(
        st.tuples(
            st.integers(0, 200),
            st.integers(0, 40),
            st.sampled_from(["charging", "idle", "waiting"]),
        ),
        min_size=1,
        max_size=5,
    ),
    st.integers(0, 60),
    st.integers(0, 500 * 24 * 60),
)
def test_partners_come_to_the_same_result(
    some: list[tuple[PartKind, int, Times]],
    parts: list[tuple[int, int, Any]],
    free: int,
    minute: int,
) -> None:
    prices = Prices(
        currency="EUR",
        tax_percent=Decimal(0),
        parts=[
            Part(kind=kind, price=Decimal(price) / 100, times=when) for kind, price, when in some
        ],
        idle_free_minutes=free,
    )
    now = begins = at(minute)
    pieces = []
    for minutes, kwh, doing in parts:
        pieces.append(Piece(now, now + timedelta(minutes=minutes), Fraction(kwh), doing))
        now = pieces[-1].ends
    found = periods(prices, pieces, MARKET, "x")
    assert datetime.fromisoformat(found[0]["start_date_time"]) == begins
    # Only the price at the beginning of each period is looked at.
    total = 0.0
    for period in found:
        here = datetime.fromisoformat(period["start_date_time"]).astimezone(MARKET)
        for kind in KINDS:
            [volume] = [
                one["volume"] for one in period["dimensions"] if one["type"] == DIMENSIONS[kind]
            ] or [0]
            number = prices.which(kind, here)
            total += volume * float(prices.parts[number].price) if number is not None else 0
    ours = cost(prices, begins, pieces, MARKET)
    assert total * 100 == pytest.approx(ours.total, abs=0.5 * len(ours.lines) + 0.02 * len(found))
    energy = sum(
        one["volume"] for period in found for one in period["dimensions"] if one["type"] == "ENERGY"
    )
    assert energy == pytest.approx(sum(kwh for _, kwh, _ in parts), abs=0.0001 * len(found))


class Partner:
    """A partner of the organisation, whose driver charges at the station."""

    def __init__(self, bench: Bench) -> None:
        self.bench = bench
        self.roaming = bench.api._app.state.roaming
        self.heard: list[tuple[str, str, Any]] = []
        self.headers: dict[str, str] = {}
        self.down = False
        for name in ("Two", "Three"):
            self.sql(
                "INSERT INTO partners (organisation_id, name, state, token_hash, their_token,"
                " versions_url, version, connected_at, roles, endpoints)"
                " SELECT id, CAST(:name AS text), 'connected', sha256(CAST(:name AS bytea)),"
                " :theirs, 'x', '2.2.1', now(), CAST(:roles AS jsonb), CAST(:endpoints AS jsonb)"
                " FROM organisations",
                name=name,
                theirs=self.roaming.seal("theirs"),
                roles='[{"role": "EMSP", "country_code": "DE", "party_id": "ABC"}]',
                endpoints='[{"identifier": "sessions", "role": "RECEIVER",'
                ' "url": "https://two.example/sessions"},'
                ' {"identifier": "cdrs", "role": "RECEIVER", "url": "https://two.example/cdrs"}]'
                if name == "Two"
                else "[]",
            )
        self.sql("UPDATE organisations SET roaming_country = 'DE', roaming_party = 'ONE'")

    def sql(self, statement: str, **values: Any) -> None:
        with self.bench.owner.begin() as db:
            db.execute(text(statement), values)

    def drives(self) -> None:
        """All sessions so far are of its drivers."""
        self.sql(
            """
            WITH given AS (
                INSERT INTO partner_permissions (organisation_id, partner_id, station_id,
                    country_code, party_id, type, uid, contract_id, method, reference, place)
                SELECT stations.organisation_id, partners.id, stations.id, 'DE', 'TWO', 'RFID',
                    'CAFE', 'DE-TWO-1', 'AUTH_REQUEST', 'yes-1', CAST(:place AS jsonb)
                FROM stations, partners WHERE partners.name = 'Two'
                RETURNING id
            )
            UPDATE charging_sessions SET partner_permission_id = given.id FROM given
            WHERE partner_permission_id IS NULL
            """,
            place='{"location": {"id": "019b0000-0000-7000-8000-000000000001", "name": "Harbour",'
            ' "address": "Quay 1", "postal_code": "24103", "city": "Kiel", "country": "DEU",'
            ' "coordinates": {"latitude": "54.0", "longitude": "10.0"}}, "number": "DE*ONE*E1",'
            ' "plug": "ccs", "kilowatts": "150"}',
        )

    def get(self, path: str, name: str = "Two") -> Any:
        shown = base64.b64encode(name.encode()).decode()
        headers = {"Authorization": f"Token {shown}"}
        answer = self.bench.api._client.get(f"/ocpi/2.2.1/{path}", headers=headers)
        assert answer.status_code == 200, answer.text
        return answer.json()["data"]

    async def ask(self, method: str, url: str, token: str, body: Any, headers: Any) -> Any:
        if self.down:
            raise PartnerError("can't be reached")
        self.headers = headers
        self.heard.append((method, url.removeprefix("https://two.example/"), body))

    def told(self) -> list[tuple[str, str, Any]]:
        self.heard = []
        portal = self.bench.api._client.portal
        assert portal
        portal.call(Pusher(self.bench.api._app.state.sessions, self.roaming).go_on)
        return self.heard


@pytest.fixture
def partner(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> Partner:
    partner = Partner(bench)
    monkeypatch.setattr(partner.roaming, "ask", partner.ask)
    return partner


def test_a_session_is_shown_while_it_goes_on(bench: Bench, partner: Partner) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), news(30, 11_000, 1))
    assert partner.get("sessions") == []
    partner.drives()
    [session] = partner.get("sessions?date_from=2020-01-01T00:00:00Z")
    [ours] = bench.sessions()
    assert (session["id"], session["status"], session["kwh"]) == (ours["id"], "ACTIVE", 10)
    assert (session["country_code"], session["party_id"]) == ("DE", "ONE")
    assert session["cdr_token"] == {
        "country_code": "DE",
        "party_id": "TWO",
        "uid": "CAFE",
        "type": "RFID",
        "contract_id": "DE-TWO-1",
    }
    assert (session["auth_method"], session["authorization_reference"]) == ("AUTH_REQUEST", "yes-1")
    # 5.35 with 19 % in it.
    assert (session["currency"], session["total_cost"]) == (
        "EUR",
        {"excl_vat": 4.5, "incl_vat": 5.35},
    )
    assert "end_date_time" not in session

    # Not every reading is news.
    bench.report(news(40, 12_000, 2))
    assert partner.get("sessions") == [session]
    partner.sql("UPDATE roaming_objects SET updated_at = now() - interval '2 minutes'")
    assert partner.get("sessions")[0]["kwh"] == 11
    assert partner.get("cdrs") == []
    # Nobody else sees it.
    assert partner.get("sessions", "Three") == []


def test_we_see_whose_driver_it_is(bench: Bench, partner: Partner) -> None:
    card = replace(start(), card_number="CAFE")
    bench.report(card)
    [session] = bench.sessions()
    assert (session["partner"], session["card_number"]) == (None, "CAFE")
    partner.drives()
    [session] = bench.sessions()
    assert (session["partner"], session["card_number"]) == ("Two", None)


def test_the_bill_says_what_it_cost(bench: Bench, partner: Partner) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start())
    partner.drives()
    bench.report(news(60, 21_000, 1), end(90, 21_000, 2))
    # Only when the cost is known.
    assert partner.get("cdrs") == []
    bill(bench)
    [session], [cdr] = partner.get("sessions"), partner.get("cdrs")
    assert (session["status"], session["total_cost"]["incl_vat"]) == ("COMPLETED", 12.35)
    assert (cdr["session_id"], cdr["cdr_token"]) == (session["id"], session["cdr_token"])
    assert (cdr["country_code"], cdr["party_id"]) == ("DE", "ONE")
    assert cdr["total_cost"] == {"excl_vat": 10.38, "incl_vat": 12.35}
    assert (cdr["total_energy"], cdr["total_time"], cdr["total_parking_time"]) == (20, 1.5, 0.5)
    assert {name: cdr[name]["incl_vat"] for name in cdr if name.endswith("_cost")} == {
        "total_cost": 12.35,
        "total_fixed_cost": 0.35,
        "total_energy_cost": 10.0,
        "total_parking_cost": 2.0,
    }
    assert cdr["total_energy_cost"]["excl_vat"] == 8.4034
    place = cdr["cdr_location"]
    assert (place["name"], place["evse_uid"]) == ("Harbour", session["evse_uid"])
    assert (place["evse_id"], place["connector_standard"]) == ("DE*ONE*E1*1", "IEC_62196_T2_COMBO")
    assert (place["connector_format"], place["connector_power_type"]) == ("CABLE", "DC")
    [tariff] = cdr["tariffs"]
    assert (tariff["party_id"], tariff["currency"]) == ("ONE", "EUR")
    found = [
        (
            (datetime.fromisoformat(one["start_date_time"]) - at(0)) / timedelta(minutes=1),
            {volume["type"]: volume["volume"] for volume in one["dimensions"]},
        )
        for one in cdr["charging_periods"]
    ]
    assert found == [
        (0, {"ENERGY": 20, "TIME": 1}),
        (60, {"ENERGY": 0}),
        (70, {"ENERGY": 0, "PARKING_TIME": 0.3333}),
    ]
    assert {one["tariff_id"] for one in cdr["charging_periods"]} == {tariff["id"]}
    # It is the same tomorrow, whatever happens to the prices or the site.
    partner.sql("UPDATE organisations SET roaming_party = 'NEW'")
    assert partner.get("cdrs") == [cdr]
    assert partner.get("cdrs", "Three") == []


def test_another_cost_takes_the_bill_back(bench: Bench, partner: Partner) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start())
    partner.drives()
    bench.report(end(90, 21_000, 2))
    bill(bench)
    [first] = partner.get("cdrs")
    # What was still on its way: the car was full after an hour.
    bench.report(news(60, 21_000, 1))
    bill(bench)
    one, back, right = partner.get("cdrs")
    assert one == first
    assert (back["credit"], back["credit_reference_id"]) == (True, first["id"])
    assert back["total_cost"] == {"excl_vat": -8.7, "incl_vat": -10.35}
    changed = {"id", "credit", "credit_reference_id", "total_cost", "last_updated"}
    assert {k: v for k, v in back.items() if k not in changed} == {
        k: v for k, v in first.items() if k not in changed
    }
    assert ("credit" in right, right["total_cost"]["incl_vat"]) == (False, 12.35)
    assert len({one["id"], back["id"], right["id"]}) == 3
    # The same once more changes nothing.
    bench.report(news(60, 21_000, 1))
    bill(bench)
    assert len(partner.get("cdrs")) == 3


def test_what_costs_nothing_is_said_too(bench: Bench, partner: Partner) -> None:
    bench.report(start(), end(60, 11_000, 1))
    partner.drives()
    bill(bench)
    [cdr] = partner.get("cdrs")
    assert (cdr["total_cost"], cdr["tariffs"]) == ({"excl_vat": 0, "incl_vat": 0}, [])
    assert cdr["total_energy"] == 10
    assert "tariff_id" not in cdr["charging_periods"][0]


def test_a_partner_is_told(bench: Bench, partner: Partner) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start())
    partner.drives()
    [(method, path, session)] = partner.told()
    [ours] = bench.sessions()
    assert (method, path) == ("PUT", f"sessions/DE/ONE/{ours['id']}")
    assert session["status"] == "ACTIVE"
    # To those whose driver it is, not to the other party that the partner speaks for.
    assert partner.headers["OCPI-to-party-id"] == "TWO"
    assert partner.told() == []

    bench.report(end(60, 11_000, 1))
    bill(bench)
    partner.down = True
    assert partner.told() == []
    partner.down = False
    partner.sql("UPDATE partners SET push_at = now()")
    done, billed = partner.told()
    assert (done[1], done[2]["status"]) == (path, "COMPLETED")
    assert billed == ("POST", "cdrs", partner.get("cdrs")[0])
    assert partner.told() == []


def test_a_station_that_is_deleted_meanwhile(bench: Bench, partner: Partner) -> None:
    bench.report(start())
    partner.drives()
    partner.get("sessions")
    partner.sql("DELETE FROM stations")
    [session] = partner.get("sessions")
    assert session["status"] == "INVALID"
    assert partner.get("sessions") == [session]
    assert partner.get("cdrs") == []
