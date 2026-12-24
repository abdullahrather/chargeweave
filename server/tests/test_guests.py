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

    def try_to_pay(self, evse: int = 1, **body: Any) -> tuple[int, Any]:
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
                found.append(verdict.verdict if verdict else "unknown")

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


def test_a_guest_who_pays_from_the_app(visit: Visit) -> None:
    status, found = visit.try_to_pay(app=True)
    assert status == 201
    # Known before anything is paid, so that the app can go on without the way back.
    assert visit.step(found["token"]) == "paying"
    page = visit.desk.line.client.get(found["url"]).text
    assert f"/de/charge/{visit.code}/1?app=1" in page
    answer = visit.desk.line.client.post(found["url"], data={"card": "works"})
    assert answer.headers["location"] == f"http://web.test/de/guest/{found['token']}?app=1"
    visit.work()
    assert visit.step(found["token"]) == "starting"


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


# The map


KIEL = "south=54.2&west=10&north=54.4&east=10.3"


def sites(visit: Visit, section: str = KIEL) -> list[dict[str, Any]]:
    status, found = visit.api.call("GET", f"/guests/sites?{section}")
    assert (status, found["more"]) == (200, False), found
    return list(found["sites"])


def details(visit: Visit, site: str) -> tuple[int, Any]:
    return visit.api.call("GET", f"/guests/sites/{site}")


@pytest.fixture
def on_the_map(visit: Visit) -> Visit:
    visit.do("UPDATE sites SET latitude = 54.3, longitude = 10.1")
    return visit


def set_outlet(visit: Visit, outlet: Any) -> tuple[int, Any]:
    station = visit.ask("SELECT id::text FROM stations")
    path = f"/organisations/{visit.bench.organisation}/stations/{station}/outlet"
    return visit.api.call("PUT", path, {"outlet": outlet}, visit.bench.token)


def test_a_driver_finds_a_place_to_charge(on_the_map: Visit) -> None:
    visit = on_the_map
    [site] = sites(visit)
    assert (site["id"], site["points"], site["free"]) == (visit.site, 2, 2)
    assert (site["kilowatts"], site["plugs"]) == (None, [])
    outlet = {"kilowatts": 22.0, "plug": "type_2"}
    status, station = set_outlet(visit, outlet)
    assert (status, station["outlet"]) == (200, outlet)
    [site] = sites(visit)
    assert (site["kilowatts"], site["plugs"]) == (22, ["type_2"])
    assert site["position"] == {"latitude": 54.3, "longitude": 10.1}

    status, found = details(visit, visit.site)
    assert (status, found["reserve"], found["name"]) == (200, 5000, site["name"])
    [station] = found["stations"]
    assert (station["code"], station["kilowatts"]) == (visit.code, 22)
    # Whoever goes there gets the same price.
    assert station["prices"] == visit.point()["prices"]
    assert station["points"] == [{"evse": 1, "state": "free"}, {"evse": 2, "state": "free"}]

    # A car that is plugged in is in the way of others, but its driver can still pay.
    visit.do("UPDATE connectors SET status = 'preparing' WHERE evse = 1")
    assert sites(visit)[0]["free"] == 1
    assert details(visit, visit.site)[1]["stations"][0]["points"][0]["state"] == "in_use"
    assert visit.point()["state"] == "free"
    visit.do("UPDATE stations SET last_seen_at = now() - interval '1 day'")
    assert sites(visit)[0]["free"] == 0
    assert details(visit, visit.site)[1]["stations"][0]["points"][1]["state"] == "offline"
    assert set_outlet(visit, None)[1]["outlet"] is None


def states(visit: Visit) -> list[str]:
    [station] = details(visit, visit.site)[1]["stations"]
    return [point["state"] for point in station["points"]]


def test_a_point_that_somebody_uses_isnt_free(on_the_map: Visit) -> None:
    visit = on_the_map
    # Somebody has paid and is about to plug in. The station says nothing about that yet.
    visit.pay()
    visit.work()
    assert visit.commands()
    assert (sites(visit)[0]["free"], states(visit)) == (1, ["in_use", "free"])
    # The car charges, and the station hasn't said that the connector is in use.
    visit.begin()
    assert (sites(visit)[0]["free"], states(visit)) == (1, ["in_use", "free"])


def test_no_station_without_prices_is_on_the_map(on_the_map: Visit) -> None:
    visit = on_the_map
    visit.do("UPDATE price_lists SET usual = false")
    assert sites(visit) == []
    assert details(visit, visit.site)[0] == 404
    # A list of its own is enough.
    visit.do("UPDATE stations SET price_list_id = (SELECT id FROM price_lists)")
    assert len(sites(visit)) == 1
    assert len(details(visit, visit.site)[1]["stations"]) == 1


def test_only_where_guests_can_pay(on_the_map: Visit) -> None:
    visit = on_the_map
    visit.allow(None)
    assert sites(visit) == []
    assert details(visit, visit.site)[0] == 404
    visit.allow(50)
    assert len(sites(visit)) == 1
    visit.api._app.state.stripe = None
    assert sites(visit) == []
    assert details(visit, visit.site)[0] == 404


@pytest.mark.parametrize(
    ("section", "there"),
    [
        ("south=54.31&west=10&north=54.4&east=10.3", False),
        ("south=54.2&west=10.2&north=54.4&east=10.3", False),
        # From Fiji to Samoa, and around the other way.
        ("south=54.2&west=170&north=54.4&east=-170", False),
        ("south=54.2&west=10&north=54.4&east=-170", True),
        ("south=-90&west=-180&north=90&east=180", True),
    ],
)
def test_sections_of_the_map(on_the_map: Visit, section: str, there: bool) -> None:
    assert bool(sites(on_the_map, section)) == there


def test_the_nearest_sites_come_first(on_the_map: Visit, monkeypatch: pytest.MonkeyPatch) -> None:
    visit = on_the_map
    base = f"/organisations/{visit.bench.organisation}"
    for name, longitude in (("Far", 10.28), ("Near", 10.151)):
        position = {"latitude": 54.3, "longitude": longitude}
        body = {"name": name, "address": "Kiel", "position": position}
        site = visit.api.call("POST", f"{base}/sites", body, visit.bench.token)[1]["id"]
        visit.api.call("PUT", f"{base}/sites/{site}/guests", {"reserve": 20}, visit.bench.token)
        # A site without charging points is of no use to anyone.
        assert name not in [one["name"] for one in sites(visit)]
        body = {"name": name, "identity": name}
        visit.api.call("POST", f"{base}/sites/{site}/stations", body, visit.bench.token)
        visit.do(
            "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
            f" SELECT organisation_id, id, 1, 1, 'available' FROM stations WHERE name = '{name}'"
        )
    names = [one["name"] for one in sites(visit)]
    assert (names[0], names[2]) == ("Near", "Far")
    monkeypatch.setattr("chargeweave.guests.MOST_SITES", 2)
    found = visit.api.call("GET", f"/guests/sites?{KIEL}")[1]
    assert ([one["name"] for one in found["sites"]], found["more"]) == (names[:2], True)
