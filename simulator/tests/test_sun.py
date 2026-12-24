"""The sun over a solar roof. The numbers to compare with come from almanacs, not from the code."""

import math
from datetime import UTC, datetime, timedelta

import pytest

from chargeweave_simulator.building import measured, taken
from chargeweave_simulator.city import SCENARIO, read
from chargeweave_simulator.sun import height, roof

CITY = read(SCENARIO)
[OFFICE] = [site for site in CITY.sites() if site.name == "Office park 1"]
HANNOVER = (52.375, 9.735)
QUARTERS = [timedelta(minutes=15 * number) for number in range(96)]


@pytest.mark.parametrize(
    ("day", "degrees"),
    # At noon it stands at 90 degrees less the latitude, and as much more or less as the tilt.
    [((2027, 6, 21), 61.1), ((2027, 12, 21), 14.2), ((2027, 3, 20), 37.6)],
)
def test_the_sun_at_noon(day: tuple[int, int, int], degrees: float) -> None:
    midnight = datetime(*day, tzinfo=UTC)
    highest = max(range(1440), key=lambda m: height(midnight + timedelta(minutes=m), *HANNOVER))
    top = height(midnight + timedelta(minutes=highest), *HANNOVER)
    assert math.degrees(math.asin(top)) == pytest.approx(degrees, abs=1)
    # 9.7 degrees east it is there 39 minutes earlier than in Greenwich.
    assert highest == pytest.approx(12 * 60 - 39, abs=10)


def test_the_longest_day_is_nearly_17_hours() -> None:
    midnight = datetime(2027, 6, 21, tzinfo=UTC)
    light = [m for m in range(1440) if height(midnight + timedelta(minutes=m), *HANNOVER) > 0]
    assert len(light) / 60 == pytest.approx(16.7, abs=0.2)
    assert light[0] == pytest.approx(3 * 60 + 5, abs=10)


def test_the_meter_goes_below_zero_when_the_roof_gives_more() -> None:
    summer, winter = datetime(2027, 6, 19, tzinfo=UTC), datetime(2027, 1, 9, tzinfo=UTC)
    most = OFFICE.solar_kw * 1000 / 230 / 3
    for midnight in (summer, winter):
        for at in (midnight + later for later in QUARTERS):
            given = roof(CITY, OFFICE, at)
            assert 0 <= given < most
            for net, building in zip(
                measured(CITY, OFFICE, at), taken(CITY, OFFICE, at), strict=True
            ):
                assert net == pytest.approx(building - given, abs=0.06)
        assert roof(CITY, OFFICE, midnight) == 0

    def month(first: datetime) -> float:
        hours = [first + timedelta(hours=hour) for hour in range(30 * 24)]
        return sum(roof(CITY, OFFICE, at) for at in hours) * 3 * 230 / 1000 / OFFICE.solar_kw

    # Kilowatt-hours of each kilowatt in Germany: about 130 in June, and about 20 in January.
    assert 90 < month(datetime(2027, 6, 1, tzinfo=UTC)) < 160
    assert 8 < month(datetime(2027, 1, 1, tzinfo=UTC)) < 35


def test_sites_without_panels_get_nothing() -> None:
    noon = datetime(2027, 6, 19, 11, tzinfo=UTC)
    [market] = [site for site in CITY.sites() if site.name == "Market 1"]
    assert roof(CITY, market, noon) == 0
    assert measured(CITY, market, noon) == taken(CITY, market, noon)
