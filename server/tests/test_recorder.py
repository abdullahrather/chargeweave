"""Sessions come out the same, however their reports arrive."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from random import Random
from typing import Any, Literal
from uuid import UUID

import pytest
from sqlalchemy import Engine, text

from chargeweave.database import Sessions
from chargeweave.gateway.events import SessionReport
from chargeweave.gateway.meter import Reading
from chargeweave.gateway.recorder import Recorder
from chargeweave.tenancy import enter

from .conftest import Api

TEN = datetime(2026, 12, 23, 10, tzinfo=UTC)


def at(minute: float) -> datetime:
    return TEN + timedelta(minutes=minute)


@dataclass
class Bench:
    api: Api
    owner: Engine
    token: str
    organisation: str
    station: str

    def record(self, work: Callable[[Recorder], Awaitable[None]]) -> None:
        async def main(sessions: Sessions) -> None:
            async with sessions.begin() as db:
                await enter(db, UUID(self.organisation))
                await work(Recorder(db, UUID(self.organisation), UUID(self.station)))

        self.api.in_server(main)

    def report(self, *reports: SessionReport) -> None:
        async def work(recorder: Recorder) -> None:
            for report in reports:
                await recorder.report(report)

        self.record(work)

    def sessions(self) -> list[dict[str, Any]]:
        """Newest first."""
        path = f"/organisations/{self.organisation}/charging-sessions"
        status, answer = self.api.call("GET", path, token=self.token)
        assert status == 200
        return list(answer)

    def readings(self, session_id: str) -> list[Any]:
        with self.owner.connect() as db:
            rows = db.execute(
                text(
                    "SELECT at, energy_wh, power_w, returned_wh, returned_w, soc"
                    " FROM meter_readings WHERE session_id = :id ORDER BY at"
                ),
                {"id": session_id},
            )
            return [tuple(row) for row in rows]


@pytest.fixture
def bench(api: Api, owner: Engine) -> Bench:
    token = api.account("mira@example.com")
    organisation = api.organisation(token)
    base = f"/organisations/{organisation}"
    site = api.post(f"{base}/sites", 201, token, name="Harbour", address="Kiel")["id"]
    station = api.post(f"{base}/sites/{site}/stations", 201, token, name="One", identity="CW-1")
    return Bench(api, owner, token, organisation, station["id"])


def whole_session(name: str, random: Random) -> list[SessionReport]:
    """Everything a station says about one session, in order. Its clock may be wrong."""
    register = Decimal(random.randrange(1_000_000))
    # Some have a meter for what cars give back, and some of these cars do.
    returned = random.choice([None, Decimal(random.randrange(1_000_000))])
    reports = []
    last = random.randrange(3, 12)
    known = random.choice([0, 1])
    for number in range(last + 1):
        # Now and then the clock is set, forwards or back.
        when = at(number * 5 + random.choice([0, 0, 0, -37, 90]))
        moment: Literal["begin", "end"] | None = (
            "begin" if number == 0 else "end" if number == last else None
        )
        reading = Reading(
            when,
            register,
            power_w=random.choice([None, Decimal(11000), Decimal(7400)]),
            returned_wh=returned,
            returned_w=random.choice([None, Decimal(0), Decimal(5000)]),
            soc=random.choice([None, Decimal(number * 5)]),
            moment=moment,
        )
        reports.append(
            SessionReport(
                name,
                when,
                evse=1 if number else None,
                connector=1 if number else None,
                sequence=number,
                offline=random.random() < 0.3,
                started=number == 0,
                ended=number == last,
                stop_reason="EVDisconnected" if number == last else None,
                # Shown at the start, or once the cable is in. Someone else's stops it.
                card_number={known: "04a1", last: "04B2"}.get(number),
                readings=[reading],
            )
        )
        register += random.randrange(1000)
        if returned is not None and random.random() < 0.3:
            returned += random.randrange(1000)
    return reports


@pytest.mark.parametrize("seed", range(12))
def test_the_order_of_reports_and_repeats_change_nothing(bench: Bench, seed: int) -> None:
    random = Random(seed)  # noqa: S311  # repeatable, no secret
    reports = whole_session("in-order", random)
    first, last = reports[0].readings[0].energy_wh, reports[-1].readings[0].energy_wh
    assert first is not None
    assert last is not None
    jumbled = [replace(report, transaction_id="jumbled") for report in reports]
    jumbled += random.sample(jumbled, 3)
    random.shuffle(jumbled)

    bench.report(*reports)
    bench.report(*jumbled)

    two, one = bench.sessions()
    assert one["energy_wh"] == float(last - first)
    returned = [report.readings[0].returned_wh or Decimal(0) for report in reports]
    assert one["returned_wh"] == float(returned[-1] - returned[0])
    assert one["started_at"] == reports[0].at.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert (one["ended_at"] is None, one["stop_reason"]) == (False, "EVDisconnected")
    assert one["doubt"] is None
    assert one["card_number"] == "04A1"
    assert two | {"id": ""} == one | {"id": ""}
    assert bench.readings(two["id"]) == bench.readings(one["id"])


def test_a_missing_report_is_noticed_until_it_arrives(bench: Bench) -> None:
    start, second, *rest = whole_session("tx", Random(1))  # noqa: S311
    bench.report(second, *rest)
    assert bench.sessions()[0]["doubt"] == "reports_missing"
    bench.report(start)
    assert bench.sessions()[0]["doubt"] is None

    start, second, *rest = whole_session("gap", Random(2))  # noqa: S311
    bench.report(start, *rest)
    assert bench.sessions()[0]["doubt"] == "reports_missing"
    bench.report(second)
    assert bench.sessions()[0]["doubt"] is None


def test_the_next_car_ends_a_session_whose_end_never_came(bench: Bench) -> None:
    async def two_cars(recorder: Recorder) -> None:
        # The second start has an earlier time: the station lost its clock when it lost power.
        assert await recorder.start_numbered(1, 1, at(0), Decimal(100), "a") == 1
        await recorder.report(
            SessionReport(
                "1",
                at(10),
                may_be_first=False,
                readings=[Reading(at(10), Decimal(900), Decimal(11000))],
            )
        )
        assert await recorder.start_numbered(1, 1, at(-500), Decimal(1200), "b") == 2
        # Another charging point has nothing to do with it.
        assert await recorder.start_numbered(2, 1, at(1), Decimal(50), "c") == 3

    bench.record(two_cars)
    other, new, old = bench.sessions()
    assert (old["doubt"], old["ended_at"], old["power_w"]) == (
        "end_unknown",
        "2026-12-23T10:10:00Z",
        None,
    )
    assert (new["ended_at"], new["doubt"], other["ended_at"]) == (None, None, None)
    path = f"/organisations/{bench.organisation}/charging-sessions?ongoing=true"
    assert bench.api.call("GET", path, token=bench.token)[1] == [other, new]

    # It comes after all.
    bench.report(
        SessionReport(
            "1",
            at(12),
            may_be_first=False,
            ended=True,
            stop_reason="PowerLoss",
            readings=[Reading(at(12), Decimal(1100), moment="end")],
        )
    )
    old = bench.sessions()[2]
    assert (old["doubt"], old["ended_at"], old["energy_wh"], old["stop_reason"]) == (
        None,
        "2026-12-23T10:12:00Z",
        1000,
        "PowerLoss",
    )


def test_a_connector_shows_the_present(bench: Bench) -> None:
    def shown() -> str:
        with bench.owner.connect() as db:
            return str(db.scalar(text("SELECT status FROM connectors")))

    with bench.owner.begin() as db:
        db.execute(
            text(
                "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
                " VALUES (:organisation, :station, 1, 1, 'available')"
            ),
            {"organisation": bench.organisation, "station": bench.station},
        )
    # While the station had no connection a car came and went.
    past = SessionReport(
        "past", at(0), evse=1, sequence=0, started=True, offline=True, status="charging"
    )
    bench.report(past)
    assert shown() == "available"

    now = SessionReport("now", at(9), evse=1, sequence=1, status="suspended_by_car")
    bench.report(now)
    assert shown() == "suspended_by_car"
    # What was said before, and the end of the session before, don't change it any more.
    bench.report(
        replace(now, sequence=0, started=True, status="charging"),
        SessionReport("past", at(5), evse=1, sequence=1, ended=True),
    )
    assert shown() == "suspended_by_car"
    bench.report(SessionReport("now", at(20), evse=1, sequence=2, ended=True))
    assert shown() == "finishing"


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 6, 7])
def test_the_short_way_for_usual_readings_changes_nothing(
    bench: Bench, seed: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    random = Random(seed)  # noqa: S311
    reports = whole_session("short", random)
    short_way = Recorder._is_next_reading
    taken = []

    async def watched(recorder: Recorder, report: SessionReport) -> bool:
        taken.append(await short_way(recorder, report))
        return taken[-1]

    async def never(*_: Any) -> bool:
        return False

    def outcome() -> tuple[dict[str, Any], list[Any]]:
        session = bench.sessions()[0]
        return session | {"id": None}, bench.readings(session["id"])

    # After each report, also before the end is known.
    monkeypatch.setattr(Recorder, "_is_next_reading", watched)
    short = []
    for report in reports:
        bench.report(report)
        short.append(outcome())
    assert any(taken)
    with bench.owner.begin() as db:
        db.execute(text("DELETE FROM charging_sessions"))
    monkeypatch.setattr(Recorder, "_is_next_reading", never)
    for report, expected in zip(reports, short, strict=True):
        bench.report(report)
        assert outcome() == expected


def test_a_session_shows_its_curve(bench: Bench) -> None:
    def reading(minute: float, energy: int, power: int | None, soc: int | None) -> Reading:
        watts = None if power is None else Decimal(power)
        level = None if soc is None else Decimal(soc)
        return Reading(at(minute), Decimal(energy), watts, soc=level)

    bench.report(
        SessionReport("1", TEN, evse=1, started=True, readings=[reading(0, 5000, None, 20)]),
        SessionReport("1", at(9), readings=[reading(9, 6500, 7400, None)]),
        SessionReport("1", at(5), readings=[reading(5, 5900, 11000, 22)]),
    )
    [session] = bench.sessions()
    path = f"/organisations/{bench.organisation}/charging-sessions/{session['id']}"
    nothing = {"returned_wh": None, "returned_w": None}
    assert bench.api.call("GET", path, token=bench.token) == (200, session)
    assert bench.api.call("GET", f"{path}/readings", token=bench.token) == (
        200,
        [
            {"at": "2026-12-23T10:00:00Z", "energy_wh": 0, "power_w": None, "soc": 20} | nothing,
            {"at": "2026-12-23T10:05:00Z", "energy_wh": 900, "power_w": 11000, "soc": 22} | nothing,
            {"at": "2026-12-23T10:09:00Z", "energy_wh": 1500, "power_w": 7400, "soc": None}
            | nothing,
        ],
    )
    nobody = f"/organisations/{bench.organisation}/charging-sessions/{UUID(int=1)}"
    for address in (nobody, f"{nobody}/readings"):
        assert bench.api.call("GET", address, token=bench.token)[0] == 404


@pytest.mark.parametrize("count", [299, 300, 301, 1000])
def test_a_long_curve_is_thinned_evenly(bench: Bench, count: int) -> None:
    readings = [Reading(at(minute), Decimal(minute)) for minute in range(count)]
    bench.report(SessionReport("1", TEN, evse=1, started=True, readings=readings))
    [session] = bench.sessions()
    path = f"/organisations/{bench.organisation}/charging-sessions/{session['id']}/readings"
    shown = [reading["energy_wh"] for reading in bench.api.call("GET", path, token=bench.token)[1]]
    assert (shown[0], shown[-1]) == (0, count - 1)
    assert min(count, 300) <= len(shown) <= 301
    steps = [after - before for before, after in pairwise(shown)]
    assert max(steps) <= -(-count // 300)


def test_what_a_car_gives_back_is_counted_apart(bench: Bench) -> None:
    def reading(minute: float, *numbers: int) -> Reading:
        energy, power, returned, back = map(Decimal, numbers)
        return Reading(at(minute), energy, power, returned, back)

    def shown() -> dict[str, Any]:
        [session] = bench.sessions()
        return {
            name: session[name] for name in ("energy_wh", "power_w", "returned_wh", "returned_w")
        }

    bench.report(
        SessionReport("1", TEN, evse=1, started=True, readings=[reading(0, 5000, 7000, 900, 0)]),
        SessionReport("1", at(5), readings=[reading(5, 7000, 0, 900, 4000)]),
        SessionReport("1", at(10), readings=[reading(10, 7000, 0, 1200, 4000)]),
    )
    assert shown() == {"energy_wh": 2000, "power_w": 0, "returned_wh": 300, "returned_w": 4000}
    [session] = bench.sessions()
    path = f"/organisations/{bench.organisation}/charging-sessions/{session['id']}/readings"
    curve = bench.api.call("GET", path, token=bench.token)[1]
    assert [one["returned_wh"] for one in curve] == [0, 0, 300]
    end = reading(15, 7000, 0, 1500, 0)
    bench.report(SessionReport("1", at(15), ended=True, readings=[end]))
    assert shown() == {"energy_wh": 2000, "power_w": None, "returned_wh": 600, "returned_w": None}
