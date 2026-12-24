"""When vehicles leave and what they need. How their cars then wait is in test_waiting.py."""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from chargeweave.prices import MARKET
from chargeweave.timetables import LATE, LOSSES, Need, Timetable, need

from .test_balancing import site
from .test_waiting import Waiting, waiting

__all__ = ["site", "waiting"]

# Monday to Friday at half past six, and on Saturdays later.
WEEK = ["06:30"] * 5 + ["09:00", None]


def table(**changes: Any) -> dict[str, Any]:
    whole = {"leaves_at": WEEK, "percent": 80, "exceptions": []} | changes
    return Timetable.model_validate(whole).model_dump(mode="json")


@pytest.mark.parametrize(
    ("after", "leaves"),
    [
        # 23 December 2026 is a Wednesday. In winter it is an hour later in Germany.
        ("2026-12-23T05:29", "2026-12-23T05:30"),
        ("2026-12-23T05:30", "2026-12-24T05:30"),
        # Its day has begun in Germany already.
        ("2026-12-22T23:30", "2026-12-23T05:30"),
        ("2026-12-26T08:00", "2026-12-28T05:30"),
        # The clocks change in the night to Sunday, 28 March 2027.
        ("2027-03-26T12:00", "2027-03-27T08:00"),
        ("2027-03-27T12:00", "2027-03-29T04:30"),
    ],
)
def test_the_next_departure(after: str, leaves: str) -> None:
    found = Timetable.model_validate(table()).next_departure(
        datetime.fromisoformat(after).replace(tzinfo=UTC)
    )
    assert found == datetime.fromisoformat(leaves).replace(tzinfo=UTC)


def test_some_days_are_different() -> None:
    days = [{"day": "2026-12-25", "leaves_at": None}, {"day": "2026-12-24", "leaves_at": "05:00"}]
    some = Timetable.model_validate(table(exceptions=days))
    assert [one.day.day for one in some.exceptions] == [24, 25]
    first = some.next_departure(datetime(2026, 12, 23, 12, tzinfo=UTC))
    assert first == datetime(2026, 12, 24, 4, tzinfo=UTC)
    assert some.next_departure(first) == datetime(2026, 12, 26, 8, tzinfo=UTC)
    never = Timetable.model_validate(table(leaves_at=[None] * 7))
    assert never.next_departure(first) is None


def needed(got: float = 10, soc: float | None = 50, **changes: Any) -> Need | None:
    now = datetime(2026, 12, 23, 20, tzinfo=UTC)
    session = SimpleNamespace(
        started_at=now - timedelta(hours=2), leaves_at=None, wanted_kwh=None, soc=soc
    )
    known: dict[str, Any] = {
        "timetable": table(),
        "battery_kwh": 100,
        "stay_hours": 8,
        "stay_kwh": 15,
    } | changes
    session.leaves_at, session.wanted_kwh = known.pop("hand", (None, None))
    return need(session, got, known.pop("now", now), **known)


def test_what_counts_first() -> None:
    leaves = datetime(2026, 12, 24, 5, 30, tzinfo=UTC)
    # From 50 to 80 percent, and some of it gets lost.
    assert needed() == Need(leaves, 10 + 30 * LOSSES, "timetable", 80)
    assert needed(soc=90) == Need(leaves, 10, "timetable", 80)
    assert needed(soc=None) == Need(leaves, 80 * LOSSES, "timetable", 80, level_unknown=True)
    assert needed(timetable=table(percent=None, kwh=25)) == Need(leaves, 25, "timetable")
    by_hand = leaves + timedelta(hours=1)
    assert needed(hand=(by_hand, 40)) == Need(by_hand, 40, "hand")
    usual = Need(datetime(2026, 12, 24, 2, tzinfo=UTC), 15, "site")
    assert needed(timetable=None) == usual
    # It stays all week, so nobody knows when it leaves.
    assert needed(timetable=table(leaves_at=[None] * 7)) == usual
    assert needed(timetable=None, stay_hours=None, stay_kwh=None) is None


def test_a_late_vehicle_still_has_to_leave() -> None:
    leaves = datetime(2026, 12, 24, 5, 30, tzinfo=UTC)
    late, gone = needed(now=leaves + LATE / 2), needed(now=leaves + LATE)
    assert late
    assert gone
    assert (late.leaves_at, gone.leaves_at) == (leaves, datetime(2026, 12, 25, 5, 30, tzinfo=UTC))


class Fleet:
    """A van that charges at the site, where cars wait for cheap electricity."""

    def __init__(self, waiting: Waiting) -> None:
        self.waiting, self.site = waiting, waiting.site
        waiting.site.station("a")
        waiting.car("a")
        body = {"name": "Van 1", "battery_kwh": 100}
        van = self.site.api.post(f"{self.site.base}/vehicles", 201, self.site.token, **body)
        self.path = f"{self.site.base}/vehicles/{van['id']}"
        waiting.alter("a", f"vehicle_id = '{van['id']}', soc = 70")

    def put(self, timetable: Any) -> tuple[int, Any]:
        body = {"timetable": timetable}
        return self.site.api.call("PUT", f"{self.path}/timetable", body, self.site.token)


@pytest.fixture
def fleet(waiting: Waiting) -> Fleet:
    return Fleet(waiting)


def test_setting_a_timetable(fleet: Fleet) -> None:
    today = datetime.now(MARKET).date()
    over, soon = (
        {"day": (today + timedelta(days=days)).isoformat(), "leaves_at": None} for days in (-1, 1)
    )
    given = {"leaves_at": WEEK, "percent": 80, "exceptions": [soon, over]}
    status, van = fleet.put(given)
    assert status == 200
    times = ["06:30:00"] * 5 + ["09:00:00", None]
    saved = {"leaves_at": times, "percent": 80, "kwh": None, "exceptions": [soon]}
    assert van["timetable"] == saved
    leaves = datetime.fromisoformat(van["leaves_at"])
    assert timedelta() < leaves - datetime.now(UTC) < timedelta(days=5)
    assert fleet.put(saved)[1] == van

    # A percentage needs to know of what.
    call, token = fleet.site.api.call, fleet.site.token
    status, problem = call("PUT", fleet.path, {"name": "Van 1"}, token)
    assert (status, problem["code"]) == (409, "battery_size_unknown")
    assert fleet.put(None)[1]["timetable"] is None
    assert call("PUT", fleet.path, {"name": "Van 1"}, token)[0] == 200
    assert fleet.put(given)[1]["code"] == "battery_size_unknown"
    log = call("GET", f"{fleet.site.base}/audit-log", token=token)[1]
    assert [entry["action"] for entry in log][:3] == [
        "vehicle.changed",
        "timetable.removed",
        "timetable.changed",
    ]


@pytest.mark.parametrize(
    "wrong",
    [
        {"leaves_at": WEEK[:6]},
        {"leaves_at": ["25:00", *WEEK[1:]]},
        {"leaves_at": ["06:30Z", *WEEK[1:]]},
        {"kwh": 20},
        {"percent": None},
        {"percent": 101},
        {"exceptions": [{"day": date(2027, 1, 1).isoformat(), "leaves_at": None}] * 2},
    ],
)
def test_a_timetable_has_to_make_sense(fleet: Fleet, wrong: dict[str, Any]) -> None:
    assert fleet.put({"leaves_at": WEEK, "percent": 80} | wrong)[0] == 422


def test_a_van_waits_by_its_timetable(fleet: Fleet) -> None:
    waiting = fleet.waiting
    # Nothing is usual at the site any more: only the timetable is left.
    path = f"{fleet.site.base}/sites/{fleet.site.id}/stay"
    assert fleet.site.api.call("PUT", path, {"stay": None}, fleet.site.token)[0] == 200
    waiting.plan()
    assert waiting.planned() == {}
    assert not fleet.site.sql("SELECT * FROM sites_to_plan()")

    leaves = (datetime.now(MARKET) + timedelta(hours=8)).strftime("%H:%M")
    fleet.put({"leaves_at": [leaves] * 7, "percent": 80})
    assert len(fleet.site.sql("SELECT * FROM sites_to_plan()")) == 1
    waiting.plan()
    assert waiting.planned() == {"a": 0}
    wish = waiting.session()["wish"]
    assert (wish["source"], wish["percent"], wish["kwh"]) == ("timetable", 80, 12)

    # It is full enough.
    waiting.alter("a", "soc = 80")
    waiting.plan()
    assert waiting.planned() == {}
