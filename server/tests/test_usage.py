"""How much the stations are used: which session counts where, and the busy hours."""

import csv
import io
from typing import Any

import pytest
from sqlalchemy import Engine

from .conftest import Api
from .test_alarms import Network


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    network.station("Two", "Market")
    return network


def charged(
    network: Network,
    station: str,
    began: str,
    ended: str | None,
    kwh: float | None,
    *,
    returned: float = 0,
    abandoned: bool = False,
    measured: str | None = None,
) -> None:
    network.sql(
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, evse,"
        " started_at, ended_at, meter_start_wh, meter_wh, returned_wh, abandoned, measured_at)"
        " SELECT organisation_id, id, gen_random_uuid()::text, 1, CAST(:began AS timestamptz),"
        " CAST(:ended AS timestamptz), 5000, 5000 + CAST(:wh AS numeric), :returned, :abandoned,"
        " CAST(:measured AS timestamptz) FROM stations WHERE id = :id",
        id=network.stations[station],
        began=began,
        ended=ended,
        wh=None if kwh is None else kwh * 1000,
        returned=returned * 1000,
        abandoned=abandoned,
        measured=measured,
    )


def get(network: Network, path: str, status: int = 200) -> Any:
    answer = network.api.call("GET", f"{network.base}{path}", token=network.token)
    assert answer[0] == status, answer
    return answer[1]


def figures(one: dict[str, Any]) -> tuple[Any, ...]:
    names = ("sessions", "energy_wh", "returned_wh", "connected_seconds")
    return tuple(one[name] for name in names)


def test_a_session_counts_on_the_day_it_began(network: Network) -> None:
    # The first one just before midnight in Germany, the second just after.
    charged(network, "One", "2026-01-05T22:59Z", "2026-01-06T00:59Z", 10)
    charged(network, "One", "2026-01-05T23:00Z", "2026-01-06T00:00Z", 7, returned=2)
    charged(network, "Two", "2026-01-07T12:00Z", "2026-01-07T13:00Z", 20)
    # Its meter said nothing.
    charged(network, "Two", "2026-01-07T14:00Z", "2026-01-07T14:30Z", None)

    found = get(network, "/usage?first=2026-01-06&last=2026-01-08")
    assert [(one["begins_on"], *figures(one)) for one in found["periods"]] == [
        ("2026-01-06", 1, 7000, 2000, 3600),
        ("2026-01-07", 2, 20000, 0, 5400),
        ("2026-01-08", 0, 0, 0, 0),
    ]
    assert figures(found["total"]) == (3, 27000, 2000, 9000)
    # The three days before.
    assert figures(found["before"]) == (1, 10000, 0, 7200)
    assert [(one["site"], *figures(one)) for one in found["sites"]] == [
        ("Market", 2, 20000, 0, 5400),
        ("Harbour", 1, 7000, 2000, 3600),
    ]
    assert [one["station"] for one in found["stations"]] == ["Two", "One"]

    harbour = network.sites["Harbour"]
    only = get(network, f"/usage?first=2026-01-06&last=2026-01-08&site_id={harbour}")
    assert figures(only["total"]) == (1, 7000, 2000, 3600)
    assert figures(only["before"]) == (1, 10000, 0, 7200)


def test_weeks_and_months_begin_with_the_report(network: Network) -> None:
    charged(network, "One", "2026-01-31T12:00Z", "2026-01-31T13:00Z", 1)
    charged(network, "One", "2026-02-02T12:00Z", "2026-02-02T13:00Z", 2)

    def begins(step: str) -> dict[str, float]:
        found = get(network, f"/usage?first=2026-01-30&last=2026-02-10&step={step}")
        return {one["begins_on"]: one["energy_wh"] for one in found["periods"]}

    # A Friday, then Mondays.
    assert begins("week") == {"2026-01-30": 1000, "2026-02-02": 2000, "2026-02-09": 0}
    assert begins("month") == {"2026-01-30": 1000, "2026-02-01": 2000}


def test_the_busy_hours(network: Network) -> None:
    def cars(first: str, last: str) -> dict[tuple[int, int], float]:
        found = get(network, f"/usage?first={first}&last={last}")["hours"]
        return {(one["weekday"], one["hour"]): one["cars"] for one in found}

    # Two Mondays: on the first, a car from 10:30 to 12:00 and one from 11:00 to 11:15.
    charged(network, "One", "2026-01-05T09:30Z", "2026-01-05T11:00Z", 5)
    charged(network, "Two", "2026-01-05T10:00Z", "2026-01-05T10:15Z", 5)
    # It came the day before the report and left at 1:00.
    charged(network, "One", "2026-01-04T12:00Z", "2026-01-05T00:00Z", 5)
    # Nobody knows when this one left; the last that was heard of it was at 13:30.
    charged(
        network, "Two", "2026-01-05T12:00Z", None, 5, abandoned=True, measured="2026-01-05T12:30Z"
    )
    found = cars("2026-01-05", "2026-01-12")
    assert len(found) == 7 * 24
    there = {hour: number for hour, number in found.items() if number}
    assert there == {(1, 0): 0.5, (1, 10): 0.25, (1, 11): 0.625, (1, 13): 0.25}


def test_hours_when_the_clocks_change(network: Network) -> None:
    # In the night of 25 October 2026 the hour from 2:00 comes twice, in March it is left out.
    charged(network, "One", "2025-10-26T00:00Z", "2025-10-26T01:00Z", 5)
    found = get(network, "/usage?first=2025-10-26&last=2025-10-26")["hours"]
    assert [one["cars"] for one in found if one["hour"] in {1, 2, 3}] == [0, 0.5, 0]
    march = get(network, "/usage?first=2025-03-30&last=2025-03-30")["hours"]
    assert [one["hour"] for one in march] == [0, 1, *range(3, 24)]


def test_what_has_not_happened_yet_makes_nothing_smaller(network: Network) -> None:
    network.sql(
        "INSERT INTO charging_sessions (organisation_id, station_id, transaction_id, evse,"
        " started_at) SELECT organisation_id, id, 'now', 1, now() - interval '50 hours'"
        " FROM stations WHERE id = :id",
        id=network.stations["One"],
    )
    with network.owner.connect() as db:
        today = db.exec_driver_sql("SELECT (now() AT TIME ZONE 'Europe/Berlin')::date").scalar_one()
    later = today.replace(year=today.year + 1) if (today.month, today.day) != (2, 29) else today
    found = get(network, f"/usage?first={today}&last={later}")["hours"]
    # It is still there, and only the hours of today have begun.
    assert found and all(one["cars"] == pytest.approx(1) for one in found)
    assert {one["weekday"] for one in found} == {today.isoweekday()}


def test_the_table_for_other_programs(network: Network) -> None:
    network.sql("UPDATE sites SET name = '=1+1' WHERE name = 'Market'")
    charged(network, "One", "2026-01-06T12:00Z", "2026-01-06T13:00Z", 7.5)
    charged(network, "Two", "2026-01-06T12:00Z", "2026-01-06T13:00Z", 1)
    status, table = network.api.call(
        "GET", f"{network.base}/usage/export?first=2026-01-01&last=2026-01-31", token=network.token
    )
    assert status == 200
    assert sorted(csv.reader(io.StringIO(table))) == [
        ["2026-01-06", "'=1+1", "1", "1000.000", "0.000", "3600"],
        ["2026-01-06", "Harbour", "1", "7500.000", "0.000", "3600"],
        ["day", "site", "sessions", "energy_wh", "returned_wh", "connected_seconds"],
    ]


@pytest.mark.parametrize(
    "asked", ["first=2026-01-02&last=2026-01-01", "first=2025-01-01&last=2026-01-02", "first=2026"]
)
def test_what_is_no_report(network: Network, asked: str) -> None:
    get(network, f"/usage?{asked}", 422)


def test_a_site_of_others(network: Network) -> None:
    other = network.api.account("omar@example.com")
    base = f"/organisations/{network.api.organisation(other)}"
    site = network.api.post(f"{base}/sites", 201, other, name="Theirs", address="Bonn")["id"]
    get(network, f"/usage?first=2026-01-01&last=2026-01-02&site_id={site}", 404)
