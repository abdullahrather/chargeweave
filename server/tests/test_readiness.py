"""Which vehicles will have enough when they leave."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from chargeweave.alarms import Watch
from chargeweave.prices import MARKET
from chargeweave.readiness import Forecast, forecast

from .test_balancing import site
from .test_timetables import Fleet, fleet
from .test_waiting import waiting

__all__ = ["fleet", "site", "waiting"]

NOW = datetime(2026, 12, 24, 1, 7, tzinfo=UTC)
HOUR = timedelta(hours=1)


@pytest.mark.parametrize(
    ("missing", "hours", "kw", "expected"),
    [
        (0, 5, 0, Forecast("ready")),
        (10, 5, 5, Forecast("on_track", NOW + 2 * HOUR)),
        (30, 5, 5, Forecast("at_risk", short_kwh=5)),
        # Nobody has to worry about so little.
        (25.5, 5, 5, Forecast("on_track", NOW + 5 * HOUR)),
        (30, 5, 0, Forecast("at_risk", short_kwh=30)),
        # It should have left an hour ago.
        (3, -1, 5, Forecast("at_risk", short_kwh=3)),
    ],
)
def test_a_forecast_without_a_plan(
    missing: float, hours: float, kw: float, expected: Forecast
) -> None:
    assert forecast(missing, NOW + hours * HOUR, NOW, kw) == expected


def test_a_forecast_by_the_plan() -> None:
    begin = NOW - timedelta(minutes=7)
    # Nothing for two hours, then ten kilowatts for one, then four.
    plan = [(begin, 0.0), (begin + 2 * HOUR, 10.0), (begin + 3 * HOUR, 4.0)]
    assert forecast(5, NOW + 9 * HOUR, NOW, 0, plan) == Forecast("on_track", begin + 2.5 * HOUR)
    assert forecast(12, NOW + 9 * HOUR, NOW, 0, plan) == Forecast("on_track", begin + 3.5 * HOUR)
    # What is left of the quarter that is going on counts, and nothing after it leaves.
    now = begin + 2.5 * HOUR
    assert forecast(12, begin + 3.5 * HOUR, now, 0, plan) == Forecast("at_risk", short_kwh=5)


def test_what_it_gives_back_it_needs_again() -> None:
    plan = [(NOW, -4.0), (NOW + 2 * HOUR, 10.0)]
    # 8 kWh, and what gets lost on the way out and in again.
    needs = 5 + 8 * 1.15**2
    ready = NOW + 2 * HOUR + needs / 10 * HOUR
    assert forecast(5, NOW + 9 * HOUR, NOW, 0, plan) == Forecast("on_track", ready)


def leaves_in(fleet: Fleet, hours: float, percent: int = 80) -> None:
    at = (datetime.now(MARKET) + hours * HOUR).strftime("%H:%M")
    assert fleet.put({"leaves_at": [at] * 7, "percent": percent})[0] == 200


def board(fleet: Fleet) -> list[dict[str, Any]]:
    path = f"{fleet.site.base}/sites/{fleet.site.id}/readiness"
    status, found = fleet.site.api.call("GET", path, token=fleet.site.token)
    assert status == 200
    return list(found)


def test_the_board_of_a_site(fleet: Fleet) -> None:
    api, base, token = fleet.site.api, fleet.site.base, fleet.site.token
    [van] = board(fleet)
    assert (van["vehicle"], van["state"], van["station"], van["soc"]) == (
        "Van 1",
        "on_track",
        "a",
        70,
    )
    # One that belongs here but is on the road, and one of another site.
    at = (datetime.now(MARKET) + 2 * HOUR).strftime("%H:%M")
    other = api.post(f"{base}/sites", 201, token, name="Other", address="Kiel")["id"]
    for name, where in (("Van 2", fleet.site.id), ("Van 3", other)):
        new = api.post(f"{base}/vehicles", 201, token, name=name, site_id=where)
        table = {"leaves_at": [at] * 7, "kwh": 20}
        path = f"{base}/vehicles/{new['id']}/timetable"
        assert api.call("PUT", path, {"timetable": table}, token)[0] == 200

    leaves_in(fleet, 9)
    fleet.waiting.plan()
    first, second = board(fleet)
    assert (first["vehicle"], first["state"], first["session_id"]) == ("Van 2", "away", None)
    assert (second["vehicle"], second["state"], second["percent"]) == ("Van 1", "on_track", 80)
    # It waits for the cheap hours, so it is ready during them.
    ready = datetime.fromisoformat(second["ready_at"])
    assert fleet.waiting.cheap < ready <= fleet.waiting.cheap + 2 * HOUR

    fleet.waiting.alter("a", "soc = 85")
    assert board(fleet)[1]["state"] == "ready"


def test_what_nobody_can_tell(fleet: Fleet) -> None:
    leaves_in(fleet, 1)
    fleet.waiting.alter("a", "started_at = now(), soc = NULL")
    assert board(fleet)[0]["state"] == "unknown"
    # A level the station doesn't know: the car took all it wanted.
    fleet.waiting.alter("a", "started_at = now() - interval '1 hour'")
    [van] = board(fleet)
    assert (van["state"], van["level_unknown"]) == ("at_risk", True)
    fleet.site.sql(
        "INSERT INTO connectors (organisation_id, station_id, evse, connector, status)"
        " SELECT organisation_id, station_id, evse, 1, 'suspended_by_car' FROM charging_sessions"
        " ON CONFLICT (station_id, evse, connector) DO UPDATE SET status = excluded.status"
    )
    assert board(fleet)[0]["state"] == "ready"


def test_a_vehicle_at_risk_is_an_alarm(fleet: Fleet) -> None:
    api, base, token = fleet.site.api, fleet.site.base, fleet.site.token
    fleet.site.sql("UPDATE stations SET last_seen_at = now(), connection_id = uuidv7()")

    def alarms() -> list[tuple[str, str, str]]:
        api.in_server(lambda db: Watch(db, api.outbox, "http://web.test/").look())
        found = api.call("GET", f"{base}/alarms?open=true", token=token)[1]
        return [(one["kind"], one["station"], one["detail"]) for one in found]

    # 70 kWh are missing, and it gets 11 kW.
    fleet.waiting.alter("a", "soc = 30")
    leaves_in(fleet, 3, percent=100)
    assert board(fleet)[0]["state"] == "at_risk"
    assert alarms() == [], "there is still time"
    leaves_in(fleet, 1.5, percent=100)
    assert alarms() == [("at_risk", "a", "Van 1")]
    assert alarms() == [("at_risk", "a", "Van 1")]

    # Technicians see that something is wrong there, but no vehicles.
    organisation = base.split("/")[-1]
    tilda = api.join(token, organisation, "tilda@example.com", "technician")
    # So do those with a role of the organisation's own that is about tickets only.
    role = api.post(f"{base}/roles", 201, token, name="Yard", permissions=["tickets.work"])
    api.join(token, organisation, "yuri@example.com", "own", own_role_id=role["own_role"]["id"])
    [alarm] = api.call("GET", f"{base}/alarms", token=tilda)[1]
    assert (alarm["kind"], alarm["station"], alarm["detail"]) == ("at_risk", "a", None)
    ticket = api.post(f"{base}/tickets", 201, tilda, title="Look", alarm_id=alarm["id"])
    assert ticket["alarm"]["detail"] is None
    seen = api.call("GET", f"{base}/tickets/{ticket['id']}", token=token)[1]
    assert seen["alarm"]["detail"] == "Van 1"
    fleet.site.sql("UPDATE alarms SET taken_at = NULL, taken_by = NULL")

    fleet.site.sql("UPDATE alarms SET raised_at = now() - interval '1 hour'")
    alarms()
    mails = {mail.to: mail.body for mail in api.outbox.sent[-3:]}
    for email in ("tilda@example.com", "yuri@example.com"):
        assert "a: won't have enough when it leaves" in mails.pop(email)
    [mail] = mails.values()
    assert "Van 1 (a): won't have enough when it leaves" in mail

    fleet.waiting.alter("a", "soc = 100")
    assert alarms() == []
    # What is usual at the site is only a guess, and no reason for an alarm.
    fleet.put(None)
    fleet.waiting.stay(5, 100)
    fleet.waiting.alter("a", "started_at = now() - interval '4 hours'")
    assert board(fleet)[0]["state"] == "at_risk"
    assert alarms() == []
