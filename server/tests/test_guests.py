"""Someone without an account stands in front of a station, pays, charges and leaves."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text

from chargeweave.commands import card_number
from chargeweave.database import Sessions
from chargeweave.gateway.events import SessionReport
from chargeweave.gateway.permission import permission
from chargeweave.tenancy import enter

from .test_costs import PRICES, add_prices, bill, wh
from .test_payments import Desk
from .test_recorder import Bench, bench

__all__ = ["bench"]


def now(minutes: float = 0) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=minutes)


class Visit:
    """A guest, the station and Stripe."""

    def __init__(self, bench: Bench) -> None:
        self.bench = bench
        self.api = bench.api
        self.desk = Desk(bench)
        self.api._app.state.stripe = self.desk.stripe
        add_prices(bench, PRICES, now(-600))
        self.site = str(self.ask("SELECT id::text FROM sites"))
        self.code = str(self.ask("SELECT guest_code FROM stations"))
        details = {"name": "Nordlicht Laden GmbH", "address": "Kiel", "tax_number": "DE1"}
        path = f"/organisations/{bench.organisation}/invoice-details"
        body = details | {"prefix": "NL-"}
        assert self.api.call("PUT", path, body, bench.token)[0] == 200
        self.allow(50)
        self.do("UPDATE stations SET connection_id = uuidv7(), last_seen_at = now()")
        self.do(
            "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
            " SELECT organisation_id, id, evse, 1, 'available'"
            " FROM stations, generate_series(1, 2) AS evse"
        )

    def allow(self, reserve: int | None) -> None:
        path = f"/organisations/{self.bench.organisation}/sites/{self.site}/guests"
        status, site = self.api.call("PUT", path, {"reserve": reserve}, self.bench.token)
        assert (status, site["guest_reserve"]) == (200, reserve)

    def do(self, statement: str) -> None:
        with self.bench.owner.begin() as db:
            db.execute(text(statement))

    def ask(self, query: str) -> Any:
        with self.bench.owner.connect() as db:
            return db.scalar(text(query))

    def point(self, evse: int = 1) -> dict[str, Any]:
        status, found = self.api.call("GET", f"/guests/points/{self.code}/{evse}")
        assert status == 200, found
        return dict(found)

    def try_to_pay(self, evse: int = 1, **body: str) -> tuple[int, Any]:
        path = f"/guests/points/{self.code}/{evse}/payments"
        return self.api.call("POST", path, {"language": "de"} | body)

    def pay(self, evse: int = 1, **body: str) -> str:
        """Pays, and returns the token."""
        status, found = self.try_to_pay(evse, **body)
        assert status == 201, found
        answer = self.desk.line.client.post(found["url"], data={"card": "works"})
        address = answer.headers["location"]
        assert address.startswith("http://web.test/de/guest/")
        return str(address.rsplit("/", 1)[1])

    def look(self, token: str) -> dict[str, Any]:
        status, found = self.api.call("GET", f"/guests/payments/{token}")
        assert status == 200, found
        return dict(found)

    def step(self, token: str) -> str:
        return str(self.look(token)["step"])

    def work(self) -> None:
        self.desk.hurry()
        self.desk.work()

    def commands(self) -> list[Any]:
        with self.bench.owner.connect() as db:
            rows = db.execute(text("SELECT id, command FROM station_commands ORDER BY id"))
            return [(row.id, row.command) for row in rows]

    def begin(self, minute: float = -30, evse: int = 1, transaction: str = "a") -> None:
        """The car is plugged in, and the station says with which number it began."""
        [*_, (command_id, command)] = self.commands()
        assert (command["kind"], command["evse"]) == ("start", evse)
        self.bench.report(
            SessionReport(
                transaction,
                now(minute),
                evse=evse,
                sequence=0,
                started=True,
                card_number=card_number(command_id),
                readings=[self.reading(minute, 1000, "begin")],
            )
        )

    def reading(self, minute: float, energy: int, moment: Any = None) -> Any:
        reading = wh(0, energy, moment)
        return type(reading)(now(minute), reading.energy_wh, moment=moment)

    def news(
        self,
        minute: float,
        energy: int,
        sequence: int,
        *,
        ended: bool = False,
        evse: int = 1,
        transaction: str = "a",
    ) -> None:
        readings = [self.reading(minute, energy, "end" if ended else None)]
        report = SessionReport(
            transaction,
            now(minute),
            evse=evse,
            sequence=sequence,
            ended=ended,
            readings=readings,
        )
        self.bench.report(report)

    def may_start(self) -> str:
        """What the gateway tells the station about the number of the last start."""
        found: list[str] = []
        starts = [one for one, command in self.commands() if command["kind"] == "start"]

        async def ask(sessions: Sessions) -> None:
            async with sessions.begin() as db:
                station = self.ask("SELECT id FROM stations")
                organisation = self.ask("SELECT id FROM organisations")
                await enter(db, organisation)
                verdict = await permission(db, organisation, station, card_number(starts[-1]))
                found.append(verdict.verdict)

        self.api.in_server(ask)
        return found[0]


@pytest.fixture
def visit(bench: Bench) -> Visit:
    return Visit(bench)


def test_a_guest_pays_charges_and_leaves(visit: Visit) -> None:
    point = visit.point()
    assert (point["organisation"], point["site"]) == ("Nordlicht Laden", "Harbour")
    assert (point["state"], point["reserve"]) == ("free", 5000)
    energy = point["prices"]["parts"][1]
    assert (energy["kind"], float(energy["price"])) == ("energy", 0.5)

    token = visit.pay()
    assert visit.step(token) == "paying"
    visit.work()
    found = visit.look(token)
    assert (found["step"], found["session"]) == ("starting", None)
    assert found["plug_in_until"]
    assert visit.may_start() == "accepted"

    visit.begin()
    visit.news(-10, 11_000, 1)
    visit.work()
    found = visit.look(token)
    assert (found["step"], found["session"]["kwh"]) == ("charging", 10)
    assert found["session"]["cost"]["total"] == 535
    assert visit.point()["state"] == "in_use"
    # Those who run the station see that it was a guest.
    assert visit.desk.payment()["session_id"] == visit.bench.sessions()[0]["id"]

    path = f"/guests/payments/{token}/stop"
    assert visit.api.call("POST", path)[1]["step"] == "stopping"
    visit.work()
    session = visit.bench.sessions()[0]["id"]
    assert visit.commands()[-1][1] == {"kind": "stop", "session_id": session}
    visit.news(-9, 11_000, 2, ended=True)
    assert visit.step(token) == "settling"
    bill(visit.bench)
    visit.work()
    found = visit.look(token)
    assert (found["step"], found["captured"], found["refunded"]) == ("paid", 535, 0)
    assert found["session"]["ended_at"]
    assert visit.api.call("POST", path)[0] == 409


def test_a_session_that_ended_before_anyone_looked(visit: Visit) -> None:
    token = visit.pay()
    visit.work()
    visit.begin()
    visit.news(-10, 11_000, 1, ended=True)
    bill(visit.bench)
    visit.work()
    visit.work()
    assert visit.look(token)["captured"] == 535


def test_a_car_that_never_comes_costs_nothing(visit: Visit) -> None:
    token = visit.pay()
    visit.work()
    visit.work()
    assert visit.step(token) == "starting"
    assert visit.point()["state"] == "in_use"
    assert visit.point(2)["state"] == "free"
    visit.do("UPDATE payments SET reserved_at = reserved_at - interval '10 minutes'")
    visit.work()
    assert visit.step(token) == "not_charged"
    assert visit.desk.at_stripe() == (0, 0)
    assert visit.point()["state"] == "free"
    # Whoever plugs in now has to pay again.
    assert visit.may_start() == "unknown"


def test_a_guest_who_thinks_again(visit: Visit) -> None:
    token = visit.pay()
    visit.work()
    assert visit.api.call("POST", f"/guests/payments/{token}/stop")[1]["step"] == "settling"
    assert visit.may_start() == "unknown"
    visit.work()
    assert visit.step(token) == "not_charged"


@pytest.mark.parametrize("status", ["rejected", "not_supported"])
def test_a_station_that_does_not_want_to(visit: Visit, status: str) -> None:
    token = visit.pay()
    visit.work()
    visit.do(f"UPDATE station_commands SET status = '{status}'")
    visit.work()
    assert visit.step(token) == "not_charged"


def test_two_guests_who_pay_at_the_same_time(visit: Visit) -> None:
    first, second = visit.pay(), visit.pay()
    visit.work()
    visit.work()
    assert sorted([visit.step(first), visit.step(second)]) == ["not_charged", "starting"]
    assert len(visit.commands()) == 1


def test_it_stops_before_the_money_is_used_up(visit: Visit) -> None:
    token = visit.pay()
    visit.work()
    visit.begin(-60)
    # 0.50 for a kWh and 0.35 at the start, so 99.3 kWh are 50 euros. It charges with 97 kW, and
    # until the next minutes are over that is too much.
    visit.news(-1, 96_000, 1)
    visit.work()
    assert visit.step(token) == "stopping"
    stops = [command for _, command in visit.commands() if command["kind"] == "stop"]
    assert len(stops) == 1

    # The station doesn't listen, so it is told again, but not all the time.
    visit.work()
    assert len(visit.commands()) == 2
    visit.do("UPDATE payments SET stop_sent_at = stop_sent_at - interval '30 seconds'")
    visit.work()
    assert len(visit.commands()) == 3
    visit.news(0, 120_000, 2, ended=True)
    bill(visit.bench)
    visit.work()
    assert visit.look(token)["captured"] == 5000


def test_it_goes_on_as_long_as_there_is_enough(visit: Visit) -> None:
    token = visit.pay()
    visit.work()
    visit.begin(-60)
    visit.news(-1, 80_000, 1)
    visit.work()
    assert visit.step(token) == "charging"


def test_a_station_that_goes_offline_after_paying(visit: Visit) -> None:
    token = visit.pay()
    visit.do("UPDATE stations SET connection_id = NULL")
    visit.work()
    visit.work()
    assert visit.step(token) == "not_charged"
    assert visit.commands() == []


def test_a_station_that_is_deleted(visit: Visit) -> None:
    token = visit.pay()
    visit.work()
    visit.do("DELETE FROM stations")
    visit.work()
    visit.work()
    found = visit.look(token)
    assert (found["step"], found["station"], found["code"]) == ("not_charged", "One", None)


def test_where_guests_can_not_pay(visit: Visit) -> None:
    assert visit.try_to_pay(3)[0] == 404
    assert visit.api.call("GET", "/guests/points/nothing/1")[0] == 404
    assert visit.api.call("GET", "/guests/payments/nothing")[0] == 404
    assert visit.api.call("POST", "/guests/payments/nothing/stop")[0] == 404

    def code() -> str:
        return str(visit.try_to_pay()[1]["code"])

    visit.do("UPDATE connectors SET status = 'faulted'")
    assert (visit.point()["state"], code()) == ("out_of_order", "point_not_free")
    visit.do("UPDATE connectors SET status = 'reserved'")
    assert (visit.point()["state"], code()) == ("in_use", "point_not_free")
    visit.do("UPDATE stations SET connection_id = NULL")
    assert (visit.point()["state"], code()) == ("offline", "point_not_free")
    visit.allow(None)
    assert (visit.point()["reserve"], code()) == (None, "guests_refused")
    # Prices can be read anyway.
    assert visit.point()["prices"]
    visit.allow(50)
    visit.api._app.state.stripe = None
    assert (visit.point()["reserve"], code()) == (None, "guests_refused")


def test_stripe_does_not_answer(visit: Visit) -> None:
    visit.desk.line.cut = lambda method, path: "before"
    status, answer = visit.try_to_pay()
    assert (status, answer["code"]) == (503, "payments_unreachable")
    assert visit.desk.payment()["state"] == "open"
    visit.work()
    assert visit.desk.payment()["state"] == "expired"


def test_too_many_tries(visit: Visit) -> None:
    visit.do("UPDATE connectors SET status = 'faulted'")
    assert [visit.try_to_pay()[0] for _ in range(61)][-2:] == [409, 429]


def test_what_guests_reserve_has_limits(visit: Visit) -> None:
    path = f"/organisations/{visit.bench.organisation}/sites/{visit.site}/guests"
    for reserve in (0, 19, 5001):
        body = {"reserve": reserve}
        assert visit.api.call("PUT", path, body, visit.bench.token)[0] == 422
