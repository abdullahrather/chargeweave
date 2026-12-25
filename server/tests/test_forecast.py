"""What a site will need, and which of the two ways to say it is the better one."""

import random
from datetime import datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import Engine

from chargeweave.forecast import HOURS, make, mean_of
from chargeweave.prices import MARKET

from .conftest import Api
from .test_alarms import Network
from .test_usage import get, network

__all__ = ["network"]


def flat(kwh: float) -> list[float]:
    return [kwh] * HOURS


def test_the_latest_weeks_count_most() -> None:
    assert mean_of([flat(10), flat(10), flat(10)])[0] == pytest.approx(10)
    # 1 and 0.8 of it.
    assert mean_of([flat(9), flat(0)])[5] == pytest.approx(5)
    # The ninth week is forgotten.
    assert mean_of([flat(1)] * 8 + [flat(1000)])[0] == pytest.approx(1)


def test_weeks_that_differ_by_chance_are_best_met_by_their_mean() -> None:
    chance = random.Random(1)  # noqa: S311  # nothing secret
    usual = [20 if 8 <= hour % 24 < 18 else 2 for hour in range(HOURS)]
    weeks = [[kwh * chance.uniform(0.3, 1.7) for kwh in usual] for _ in range(12)]
    made = make(weeks)
    assert made and made.method == "mean"
    assert made.mean_off < 0.85 * made.last_week_off
    assert made.trials == 4


def test_after_a_change_last_week_says_more() -> None:
    # Six weeks ago the site grew, and then again and again.
    made = make([flat(kwh) for kwh in (90, 80, 70, 60, 50, 40, 10, 10)])
    assert made and made.method == "last_week"
    assert made.week == flat(90)
    assert made.last_week_off == pytest.approx(10)


def test_a_week_is_only_judged_by_those_before_it() -> None:
    # Only the latest week is another one. The mean of what came before can't know that.
    made = make([flat(50), flat(10), flat(10), flat(10)])
    assert made and made.trials == 2
    assert made.mean_off == made.last_week_off == pytest.approx(20)


def test_too_few_weeks_make_no_forecast() -> None:
    assert make([flat(1)] * 3) is None
    assert make([]) is None


def session(
    network: Network, began: datetime, ended: datetime | None, *readings: tuple[datetime, float]
) -> None:
    """A car at station One, with what the meter said in kWh."""
    network.sql(
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, evse,"
        " started_at, ended_at, meter_start_wh, meter_wh) SELECT organisation_id, id,"
        " gen_random_uuid()::text, 1, :began, :ended, 0, :wh FROM stations WHERE id = :id",
        id=network.stations["One"],
        began=began,
        ended=ended,
        wh=max((kwh for _, kwh in readings), default=0) * 1000,
    )
    for at, kwh in readings:
        network.sql(
            "INSERT INTO meter_readings (organisation_id, session_id, at, energy_wh)"
            " SELECT organisation_id, id, :at, :wh FROM charging_sessions WHERE started_at = :began"
            " ON CONFLICT DO NOTHING",
            at=at,
            wh=kwh * 1000,
            began=began,
        )


def forecast(network: Network) -> Any:
    return get(network, f"/sites/{network.sites['Harbour']}/forecast")


def test_energy_counts_in_the_hours_in_which_it_flowed(network: Network) -> None:
    today = datetime.now(MARKET).replace(hour=0, minute=0, second=0, microsecond=0)
    for weeks in range(1, 5):
        # From half past ten: 11 kWh in an hour. The car stays until the evening.
        began = today - timedelta(weeks=weeks) + timedelta(hours=10, minutes=30)
        full = began + timedelta(hours=1)
        session(network, began, began + timedelta(hours=8), (began, 0), (full, 11))
    found = forecast(network)
    assert (found["weeks"], found["tried_on_weeks"]) == (4, 2)
    assert found["mean_off_kwh"] == found["last_week_off_kwh"] == 0
    first, *others = found["days"]
    assert first["day"] == f"{today:%Y-%m-%d}"
    assert {hour: kwh for hour, kwh in enumerate(first["hours"]) if kwh} == {10: 5.5, 11: 5.5}
    assert first["kwh"] == 11
    assert len(others) == 6 and not any(one["kwh"] for one in others)


def test_a_station_without_readings_and_a_car_over_midnight(network: Network) -> None:
    today = datetime.now(MARKET).replace(hour=0, minute=0, second=0, microsecond=0)
    # Its first car came four weeks ago, one that nobody has a reading of.
    session(network, today - timedelta(weeks=4), today - timedelta(weeks=4, hours=-1))
    # The meter only spoke at the end: 20 kWh in two hours, one of them today.
    late = today - timedelta(hours=1)
    session(network, late, None, (late, 0), (today + timedelta(hours=1), 20))
    for weeks in range(2, 5):
        began = today - timedelta(weeks=weeks - 1, hours=1)
        session(network, began, began + timedelta(hours=2), (began, 0))
        network.sql(
            "UPDATE charging_sessions SET meter_wh = 20000 WHERE started_at = :at", at=began
        )
    days = forecast(network)["days"]
    assert days[0]["hours"][0] == pytest.approx(10)
    # Six days on is where yesterday was: today doesn't count yet.
    assert days[6]["hours"][23] == pytest.approx(10)
    assert sum(day["kwh"] for day in days) == pytest.approx(20)


def test_a_new_site_has_no_forecast(network: Network) -> None:
    today = datetime.now(MARKET)
    assert forecast(network)["weeks"] == 0
    session(network, today - timedelta(days=27), today - timedelta(days=26))
    found = forecast(network)
    assert (found["weeks"], found["weeks_needed"], found["method"], found["days"]) == (
        *(3, 4, None),
        [],
    )


def test_a_site_of_others(api: Api, owner: Engine, network: Network) -> None:
    other = api.account("omar@example.com")
    base = f"/organisations/{api.organisation(other)}"
    site = api.post(f"{base}/sites", 201, other, name="Theirs", address="Bonn")["id"]
    get(network, f"/sites/{site}/forecast", 404)
