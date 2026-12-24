"""What sessions cost: from their readings, once they are over, and again when more is reported."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from sqlalchemy import text

from chargeweave.costs import Biller, pieces
from chargeweave.database import Sessions
from chargeweave.gateway.events import SessionReport
from chargeweave.gateway.meter import Reading

from .test_recorder import Bench, at, bench

__all__ = ["bench"]

EUR = {"currency": "EUR", "tax_percent": 19}
PRICES = {
    **EUR,
    "idle_free_minutes": 10,
    "parts": [
        {"kind": "start", "price": 0.35},
        {"kind": "energy", "price": 0.50},
        {"kind": "idle", "price": 6},
    ],
}


def seen(*readings: tuple[float, float]) -> list[tuple[datetime, Fraction]]:
    return [(at(minute), Fraction(kwh)) for minute, kwh in readings]


def cut(*args: Any) -> list[tuple[float, str, float]]:
    """The minutes, what the car did and the energy of each piece."""
    return [
        ((piece.ends - piece.begins) / timedelta(minutes=1), piece.doing, float(piece.kwh))
        for piece in pieces(*args)
    ]


def test_a_car_that_is_full_only_stands_there() -> None:
    readings = seen((0, 0), (30, 5), (60, 10), (90, 10))
    assert cut(at(0), at(120), readings, Fraction(10)) == [
        (30, "charging", 5),
        (30, "charging", 5),
        (30, "idle", 0),
        (30, "idle", 0),
    ]


def test_what_a_car_takes_for_itself_is_no_charging() -> None:
    # 80 W for its computers, which cost what they cost.
    assert cut(at(0), at(60), [], Fraction("0.08")) == [(60, "idle", 0.08)]


def test_short_pauses_count_as_charging_if_it_goes_on() -> None:
    readings = seen((2, 0), (10, 1), (14, 1), (20, 2), (25, 2), (30, 3), (33, 3))
    found = cut(at(0), at(34), readings, Fraction(3))
    assert [doing for _, doing, _ in found] == [
        *("charging", "charging", "charging", "charging"),
        # Five minutes are a pause, and at the end every minute counts.
        *("idle", "charging", "idle", "idle"),
    ]


def test_a_car_that_may_not_charge_waits() -> None:
    held = [(at(10), at(40)), (at(50), at(55))]
    assert cut(at(0), at(60), [], Fraction(), held) == [
        (10, "idle", 0),
        (30, "waiting", 0),
        (10, "idle", 0),
        (5, "waiting", 0),
        (5, "idle", 0),
    ]


def test_a_session_without_length_has_all_its_energy() -> None:
    assert cut(at(5), at(0), seen((0, 1)), Fraction(7)) == [(0, "charging", 7)]


@given(
    st.lists(st.tuples(st.integers(-20, 80), st.integers(-5, 30))),
    st.integers(0, 25),
    st.lists(st.tuples(st.integers(-20, 80), st.integers(0, 30))),
)
def test_no_energy_and_no_time_gets_lost(
    readings: list[tuple[int, int]], whole: int, held: list[tuple[int, int]]
) -> None:
    spans = [(at(begins), at(begins + length)) for begins, length in held]
    found = pieces(at(0), at(60), sorted(seen(*readings)), Fraction(whole), spans)
    assert sum(piece.kwh for piece in found) == whole
    assert all(piece.kwh >= 0 for piece in found)
    assert found[0].begins == at(0)
    assert found[-1].ends == at(60)
    assert all(one.ends == two.begins for one, two in pairwise(found))


# With the database.


def add_prices(bench: Bench, prices: dict[str, Any], since: datetime, name: str = "Usual") -> str:
    """Prices that have counted for some time, which nobody can ask for."""
    path = f"/organisations/{bench.organisation}/price-lists"
    known = bench.api.call("GET", path, token=bench.token)[1]
    if ids := [one["id"] for one in known if one["name"] == name]:
        listed = bench.api.post(f"{path}/{ids[0]}/versions", 201, bench.token, prices=prices)
    else:
        listed = bench.api.post(path, 201, bench.token, name=name, prices=prices)
    with bench.owner.begin() as db:
        db.execute(
            text("UPDATE price_list_versions SET valid_from = :since WHERE id = :id"),
            {"since": since, "id": listed["versions"][0]["id"]},
        )
    return str(listed["id"])


def bill(bench: Bench) -> None:
    async def look(sessions: Sessions) -> None:
        await Biller(sessions).look()

    for _ in range(50):
        bench.api.in_server(look)
        with bench.owner.connect() as db:
            if not db.scalar(text("SELECT count(*) FROM charging_sessions WHERE cost_due")):
                return
    pytest.fail("the costs are still due")


def costs(bench: Bench, session_id: str) -> dict[str, Any]:
    path = f"/organisations/{bench.organisation}/charging-sessions/{session_id}/costs"
    status, found = bench.api.call("GET", path, token=bench.token)
    assert status == 200, found
    return dict(found)


def wh(minute: float, energy: int, moment: Any = None) -> Reading:
    return Reading(at(minute), Decimal(energy), moment=moment)


def start(name: str = "a", minute: float = 0) -> SessionReport:
    return SessionReport(
        name, at(minute), evse=1, sequence=0, started=True, readings=[wh(minute, 1000, "begin")]
    )


def news(minute: float, energy: int, sequence: int, name: str = "a") -> SessionReport:
    return SessionReport(name, at(minute), evse=1, sequence=sequence, readings=[wh(minute, energy)])


def end(minute: float, energy: int, sequence: int, name: str = "a") -> SessionReport:
    readings = [wh(minute, energy, "end")]
    return SessionReport(name, at(minute), evse=1, sequence=sequence, ended=True, readings=readings)


def test_a_session_costs_what_its_prices_say(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), news(30, 11_000, 1))
    [session] = bench.sessions()
    assert session["cost"] is None
    found = costs(bench, session["id"])
    assert (found["so_far"]["total"], found["results"]) == (535, [])

    # 20 kWh until 11:00, and half an hour of standing there, of which ten minutes are free.
    bench.report(news(60, 21_000, 2), news(90, 21_000, 3), end(90, 21_000, 4))
    bill(bench)
    found = costs(bench, session["id"])
    assert found["price_list"]["name"] == "Usual"
    assert found["so_far"] is None
    [result] = found["results"]
    assert [(line["kind"], line["quantity"], line["amount"]) for line in result["lines"]] == [
        ("start", 1, 35),
        ("energy", 20, 1000),
        ("idle", 0.333333, 200),
    ]
    assert (result["currency"], result["total"], result["tax"]) == ("EUR", 1235, 197)
    [idle] = result["lines"][2]["spans"]
    assert datetime.fromisoformat(idle["begins"]) == at(70)
    assert bench.sessions()[0]["cost"] == {"currency": "EUR", "amount": 1235}


def test_a_late_report_brings_a_new_result_and_the_old_one_stays(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    # The reading at 11:00 is still on its way, so it looks as if the car charged slowly.
    bench.report(start(), end(90, 21_000, 2))
    bill(bench)
    bench.report(news(60, 21_000, 1))
    bill(bench)
    # The same once more changes nothing.
    bench.report(news(60, 21_000, 1))
    bill(bench)
    [session] = bench.sessions()
    assert [result["total"] for result in costs(bench, session["id"])["results"]] == [1235, 1035]
    assert session["cost"]["amount"] == 1235


def test_the_prices_at_the_start_count_to_the_end(bench: Bench) -> None:
    add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": 0.5}]}, at(-60))
    add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": 1}]}, at(30))
    bench.report(start(), end(60, 11_000, 1), start("b", 61), end(90, 11_000, 1, "b"))
    bill(bench)
    assert [one["cost"]["amount"] for one in bench.sessions()] == [1000, 500]


def test_a_start_that_is_reported_late_brings_its_prices(bench: Bench) -> None:
    add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": 0.5}]}, at(-60))
    add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": 1}]}, at(30))
    bench.report(news(40, 1000, 1), end(60, 11_000, 2))
    bill(bench)
    assert bench.sessions()[0]["cost"]["amount"] == 1000
    bench.report(start())
    bill(bench)
    assert bench.sessions()[0]["cost"]["amount"] == 500


def test_a_station_uses_its_own_list_before_the_one_of_its_site(bench: Bench) -> None:
    base = f"/organisations/{bench.organisation}"
    lists = [
        add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": price}]}, at(-60), name)
        for name, price in (("Usual", 0.1), ("Site", 0.2), ("Station", 0.3))
    ]
    [site] = bench.api.call("GET", f"{base}/sites", token=bench.token)[1]
    where = [None, f"{base}/sites/{site['id']}", f"{base}/stations/{bench.station}"]
    for number, path in enumerate(where):
        if path:
            choice = {"price_list_id": lists[number]}
            assert bench.api.call("PUT", f"{path}/price-list", choice, bench.token)[0] == 204
        name, minute = str(number), number * 60
        bench.report(start(name, minute), end(minute + 30, 11_000, 1, name))
    bill(bench)
    assert [one["cost"]["amount"] for one in bench.sessions()] == [300, 200, 100]


def test_a_deleted_list_still_explains_its_sessions(bench: Bench) -> None:
    base = f"/organisations/{bench.organisation}"
    old = add_prices(bench, PRICES, at(-60), "Old")
    bench.report(start())
    assert bench.api.call("DELETE", f"{base}/price-lists/{old}", token=bench.token)[0] == 204
    # Its name is free again, and new sessions cost nothing now.
    bench.api.post(f"{base}/price-lists", 201, bench.token, name="Old", prices=PRICES)
    bench.report(end(30, 11_000, 1), start("b", 40), end(50, 11_000, 1, "b"))
    bill(bench)
    free, session = bench.sessions()
    assert (free["cost"], session["cost"]["amount"]) == (None, 535)
    assert costs(bench, session["id"])["price_list"] == {"id": old, "name": "Old"}
    assert costs(bench, free["id"])["price_list"] is None


def test_a_session_whose_end_nobody_reported_costs_what_is_known(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), news(30, 11_000, 1), start("b", 60))
    bill(bench)
    [_, session] = bench.sessions()
    assert (session["doubt"], session["cost"]["amount"]) == ("end_unknown", 535)


def test_time_without_power_is_free(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start())
    [session] = bench.sessions()
    with bench.owner.begin() as db:
        for minute, amps in ((0, 0), (60, 16)):
            db.execute(
                text(
                    "INSERT INTO power_reasons (organisation_id, session_id, at, reason, amps,"
                    " phases, cars, others) VALUES (:organisation, :session, :at, 'price', :amps,"
                    " 3, 1, 0)"
                ),
                {
                    "organisation": bench.organisation,
                    "session": session["id"],
                    "at": at(minute),
                    "amps": amps,
                },
            )
    bench.report(news(60, 1000, 1), end(120, 11_000, 2))
    bill(bench)
    # The start and 10 kWh, and nothing for the hour before.
    assert bench.sessions()[0]["cost"]["amount"] == 535


def test_an_organisation_with_costs_can_be_deleted(bench: Bench) -> None:
    add_prices(bench, PRICES, at(-60))
    bench.report(start(), end(30, 11_000, 1))
    bill(bench)
    with bench.owner.begin() as db:
        # A database that has grown over time may begin with the prices.
        db.execute(text("DELETE FROM price_lists"))
        db.execute(text("DELETE FROM organisations"))
        assert db.scalar(text("SELECT count(*) FROM session_costs")) == 0


def test_a_clock_that_is_ahead_gets_no_prices_from_the_future(bench: Bench) -> None:
    base = f"/organisations/{bench.organisation}/price-lists"
    listed = add_prices(bench, {**EUR, "parts": [{"kind": "energy", "price": 0.5}]}, at(-60))
    soon = datetime.now(UTC) + timedelta(days=1)
    dear = {**EUR, "parts": [{"kind": "energy", "price": 9}]}
    versions = bench.api.post(
        f"{base}/{listed}/versions",
        201,
        bench.token,
        prices=dear,
        valid_from=soon.isoformat(),
    )["versions"]
    minute = (soon - at(0)) / timedelta(minutes=1) + 60
    bench.report(start(minute=minute), end(minute + 30, 11_000, 1))
    bill(bench)
    assert bench.sessions()[0]["cost"]["amount"] == 500
    path = f"{base}/{listed}/versions/{versions[0]['id']}"
    assert bench.api.call("DELETE", path, token=bench.token)[0] == 204
