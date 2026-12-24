"""Whoever has paid gets an invoice over exactly that, and no number is missing."""

import random
from typing import Any

import pytest
from sqlalchemy import text

from chargeweave import invoice_pdf
from chargeweave.models import Invoice

from .test_costs import PRICES, add_prices, bill, end, news, start
from .test_guests import Visit, visit
from .test_ledger import get
from .test_payments import HALF_AN_HOUR_IDLE, LATE, Desk
from .test_recorder import Bench, at, bench

__all__ = ["bench", "visit"]

SELLER = {
    "name": "Nordlicht Laden GmbH",
    "address": "Kai 4\n24103 Kiel",
    "tax_number": "DE123456789",
    "prefix": "NL-",
}


@pytest.fixture
def desk(bench: Bench) -> Desk:
    describe(bench)
    add_prices(bench, PRICES, at(-60))
    bench.report(start())
    return Desk(bench)


def describe(bench: Bench, **changes: str) -> None:
    path = f"/organisations/{bench.organisation}/invoice-details"
    assert bench.api.call("PUT", path, SELLER | changes, bench.token)[0] == 200


def invoices(bench: Bench) -> list[Any]:
    with bench.owner.connect() as db:
        return list(db.execute(text("SELECT * FROM invoices ORDER BY id")).mappings())


def words(invoice: Any) -> dict[str, Any]:
    """What the page says."""
    return invoice_pdf._words(Invoice(**invoice))


def test_an_invoice_over_what_was_taken(desk: Desk) -> None:
    desk.reserve()
    desk.bench.report(end(30, 11_000, 1))
    bill(desk.bench)
    assert invoices(desk.bench) == []
    desk.work()
    [invoice] = invoices(desk.bench)
    assert (invoice["number"], invoice["total"], invoice["tax"]) == ("NL-00001", 535, 85)
    page = words(invoice)
    assert page["rows"] == [
        ["Start", "", "", "€0.35"],
        ["Energy", "10.000 kWh", "€0.50", "€5.00"],
    ]
    assert page["sums"] == [["Net", "€4.50"], ["VAT 19 %", "€0.85"]]
    assert page["total"] == ["Total", "€5.35"]
    [listed] = desk.payment()["invoices"]
    assert (listed["number"], listed["cancels"]) == ("NL-00001", None)
    # Who it is from now doesn't matter to those that are there.
    describe(desk.bench, name="Someone else")
    assert words(invoices(desk.bench)[0])["seller"] == "Nordlicht Laden GmbH"


def test_what_was_more_than_reserved_is_not_on_it(desk: Desk) -> None:
    desk.reserve(400)
    desk.bench.report(end(30, 11_000, 1))
    bill(desk.bench)
    desk.work()
    [invoice] = invoices(desk.bench)
    assert (invoice["total"], invoice["tax"]) == (400, 64)
    assert words(invoice)["rows"][-1] == ["Not charged", "", "", "-€1.35"]


def test_what_is_given_back_cancels_it(desk: Desk) -> None:
    desk.reserve()
    desk.bench.report(*HALF_AN_HOUR_IDLE)
    bill(desk.bench)
    desk.work()
    desk.bench.report(LATE)
    bill(desk.bench)
    desk.work()
    cost = desk.bench.sessions()[0]["cost"]["amount"]
    first, cancelled, second = invoices(desk.bench)
    assert [one["number"] for one in (first, cancelled, second)] == [
        "NL-00001",
        "NL-00002",
        "NL-00003",
    ]
    assert [one["total"] for one in (first, cancelled, second)] == [1235, -1235, cost]
    assert first["tax"] == -cancelled["tax"]
    assert cancelled["cancels"] == first["id"]
    page = words(cancelled)
    assert (page["title"], page["cancels"]) == ("Cancellation", "Cancels invoice NL-00001")
    assert page["rows"][0] == ["Start", "", "", "-€0.35"]

    # More again, which nobody is asked for.
    desk.bench.report(news(61, 21_000, 3))
    bill(desk.bench)
    desk.work()
    assert len(invoices(desk.bench)) == 3


def test_none_that_is_wrong_already(desk: Desk) -> None:
    """The late reading comes after the capture was ordered and before it is done."""
    desk.reserve()
    desk.bench.report(*HALF_AN_HOUR_IDLE)
    bill(desk.bench)
    desk.bench.report(LATE)
    bill(desk.bench)
    desk.work()
    [invoice] = invoices(desk.bench)
    assert invoice["total"] == desk.bench.sessions()[0]["cost"]["amount"]


def test_whatever_breaks_no_number_is_missing(desk: Desk) -> None:
    desk.reserve()
    chance = random.Random(4)  # noqa: S311  # no secret
    desk.line.cut = lambda method, path: chance.choice(["before", "after", "after", None])
    for reports in (HALF_AN_HOUR_IDLE, (LATE,)):
        desk.bench.report(*reports)
        bill(desk.bench)
        for _ in range(60):
            desk.hurry()
            desk.work(1)
    found = invoices(desk.bench)
    assert [one["number"] for one in found] == ["NL-00001", "NL-00002", "NL-00003"]
    _, taken, given = desk.money()
    assert given > 0
    assert sum(one["total"] for one in found) == taken - given


def test_guests_who_leave_at_the_same_time(visit: Visit) -> None:
    tokens = []
    for evse in (1, 2):
        tokens.append(visit.pay(evse))
        visit.work()
        visit.begin(-30, evse, f"t{evse}")
        visit.news(-10, 11_000, 1, evse=evse, transaction=f"t{evse}", ended=True)
    bill(visit.bench)
    visit.work()
    visit.work()
    assert [visit.step(token) for token in tokens] == ["paid", "paid"]
    assert [one["number"] for one in invoices(visit.bench)] == ["NL-00001", "NL-00002"]


def finished(visit: Visit, **body: Any) -> str:
    token = visit.pay(**body)
    visit.work()
    visit.begin()
    visit.news(-10, 11_000, 1, ended=True)
    bill(visit.bench)
    visit.work()
    visit.work()
    return token


def test_a_guest_gets_the_file_and_can_have_it_sent(visit: Visit) -> None:
    company = "Spedition Weber GmbH\nHafenstr. 12\n20457 Hamburg"
    token = finished(visit, bill_to=company)
    [one] = visit.look(token)["invoices"]
    [invoice] = invoices(visit.bench)
    page = words(invoice)
    assert (page["title"], page["bill_to"]) == ("Rechnung", company)
    assert page["rows"][1] == ["Energie", "10,000 kWh", "0,50\u00a0€", "5,00\u00a0€"]

    answer = visit.api._client.get(f"/guests/payments/{token}/invoices/{one['id']}")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "application/pdf"
    assert "NL-00001.pdf" in answer.headers["content-disposition"]
    assert answer.content.startswith(b"%PDF")

    path = f"/guests/payments/{token}/invoices/email"
    assert visit.api.call("POST", path, {"email": "gast@example.com"})[0] == 204
    mail = visit.api.outbox.sent[-1]
    assert (mail.to, mail.subject) == (
        "gast@example.com",
        "Ihre Rechnung von Nordlicht Laden GmbH",
    )
    assert token in mail.body
    [file] = mail.files
    assert (file.name, file.pdf) == ("NL-00001.pdf", answer.content)
    tries = [visit.api.call("POST", path, {"email": "gast@example.com"})[0] for _ in range(5)]
    assert tries == [204, 204, 204, 204, 429]

    # Another guest with another token doesn't get at it.
    other = visit.pay(2)
    assert visit.api.call("GET", f"/guests/payments/{other}/invoices/{one['id']}")[0] == 404
    path = f"/guests/payments/{other}/invoices/email"
    status, problem = visit.api.call("POST", path, {"email": "gast@example.com"})
    assert (status, problem["code"]) == (409, "no_invoice")


def test_the_mail_server_does_not_answer(visit: Visit, monkeypatch: pytest.MonkeyPatch) -> None:
    token = finished(visit)

    async def fail(_: Any) -> None:
        raise ConnectionRefusedError

    monkeypatch.setattr(visit.api.outbox, "send", fail)
    path = f"/guests/payments/{token}/invoices/email"
    status, problem = visit.api.call("POST", path, {"email": "gast@example.com"})
    assert (status, problem["code"]) == (503, "mail_unreachable")


def test_it_has_to_be_known_who_they_are_from(bench: Bench) -> None:
    [site] = get(bench, "/sites")
    path = f"/organisations/{bench.organisation}/sites/{site['id']}/guests"
    status, problem = bench.api.call("PUT", path, {"reserve": 50}, bench.token)
    assert (status, problem["code"]) == (409, "invoice_details_missing")
    assert get(bench, "/invoice-details") is None
    describe(bench)
    assert get(bench, "/invoice-details") == SELLER
    assert bench.api.call("PUT", path, {"reserve": 50}, bench.token)[0] == 200


@pytest.mark.parametrize(
    "wrong",
    [
        {"name": " "},
        {"address": ""},
        {"address": "Kai 4\x00"},
        {"tax_number": ""},
        {"prefix": "2027"},
        {"prefix": "A B"},
    ],
)
def test_what_can_not_be_on_an_invoice(bench: Bench, wrong: dict[str, str]) -> None:
    path = f"/organisations/{bench.organisation}/invoice-details"
    assert bench.api.call("PUT", path, SELLER | wrong, bench.token)[0] == 422


def test_names_are_never_read_as_markup_and_any_letters_work(visit: Visit) -> None:
    token = finished(visit, bill_to='#panic("no") *b* $x$ 北京 Привет ✓')
    [one] = visit.look(token)["invoices"]
    answer = visit.api._client.get(f"/guests/payments/{token}/invoices/{one['id']}")
    assert answer.content.startswith(b"%PDF")


def test_how_numbers_are_written() -> None:
    money = invoice_pdf.write_money
    assert money("de", 1234.5, "EUR") == "1.234,50\u00a0€"
    assert money("en", -1234.5, "EUR") == "-€1,234.50"
    assert money("en", 0.4925, "EUR", most=4) == "€0.4925"
    assert money("de", 0.5, "CHF", most=4) == "0,50\u00a0CHF"
    assert invoice_pdf.write_number("en", 19, 0, most=2) == "19"
    assert invoice_pdf.write_number("de", 7.7, 0, most=2) == "7,7"
