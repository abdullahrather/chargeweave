"""What a solar roof gives, by the height of the sun and the clouds."""

import math
import random
from datetime import UTC, datetime, timedelta

from chargeweave_simulator.city import City, Site

VOLTS = 230
# Air, dust and heat take a part of what is written on the panels, even at noon in June.
CLEAR = 0.85
# Clouds come and go this often, all at once.
CLOUDS = timedelta(minutes=5)


def height(at: datetime, latitude: float, longitude: float) -> float:
    """The sine of the sun's angle above the horizon, right to about a degree."""
    at = at.astimezone(UTC)
    day = at.timetuple().tm_yday + at.hour / 24
    tilt = math.radians(-23.44) * math.cos(2 * math.pi * (day + 10) / 365.25)
    # The sun is up to 16 minutes early or late.
    turn = 2 * math.pi * (day - 81) / 364
    minutes = 9.87 * math.sin(2 * turn) - 7.53 * math.cos(turn) - 1.5 * math.sin(turn)
    hours = at.hour + at.minute / 60 + minutes / 60 + longitude / 15 - 12
    north = math.radians(latitude)
    return math.sin(north) * math.sin(tilt) + math.cos(north) * math.cos(tilt) * math.cos(
        math.radians(15 * hours)
    )


def roof(city: City, site: Site, at: datetime) -> float:
    """The amps that it gives on each phase. The whole city has the same bright and dull days."""
    up = height(at, site.latitude, site.longitude)
    if not site.solar_kw or up <= 0:
        return 0
    day = random.Random(f"{city.seed}-sky-{at.astimezone(city.timezone).date()}")  # noqa: S311
    # Of the sun that gets through, on this day and in these minutes.
    clearest, dullest = day.uniform(0.3, 1), day.uniform(0.15, 0.9)
    slot = int(at.timestamp() / CLOUDS.total_seconds())
    now = random.Random(f"{city.seed}-clouds-{site.name}-{slot}")  # noqa: S311
    through = clearest * now.uniform(dullest, 1)
    return site.solar_kw * 1000 * CLEAR * up * through / VOLTS / 3
