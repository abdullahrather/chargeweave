"""A battery that does what it is told."""

import asyncio
from typing import Any

import pytest

from chargeweave_simulator.battery import THROUGH, Battery, add_batteries, run
from chargeweave_simulator.building import Meter
from chargeweave_simulator.city import SCENARIO, read

HOUR = 3600


def battery(full: float) -> Battery:
    return Battery(kwh=100, kw=50, full=full, _at=0)


def test_it_fills_and_empties_with_losses() -> None:
    one = battery(0.2)
    one.hear(20_000, HOUR, now=0)
    one.go_on(0, used=0)
    assert one.watts == 20_000
    assert one.amps == pytest.approx(20_000 / 690)
    one.go_on(HOUR, used=90_000)
    # The order has run out.
    assert one.watts == 0
    assert one.took == pytest.approx(20)
    assert one.full == pytest.approx(0.2 + 0.2 * THROUGH)
    one.hear(-19_000, 2 * HOUR, now=HOUR)
    one.go_on(HOUR, used=90_000)
    one.go_on(2 * HOUR, used=90_000)
    assert one.gave == pytest.approx(19)
    assert one.full == pytest.approx(0.2 + 0.2 * THROUGH - 0.19 / THROUGH)


def test_it_never_gives_more_than_is_used_or_than_it_can() -> None:
    one = battery(0.5)
    one.hear(-40_000, 60, now=0)
    for used, gives in ((30_000, 30_000), (90_000, 40_000), (-5000, 0)):
        one.go_on(1, used)
        assert one.watts == -gives
    one.hear(80_000, 60, now=1)
    one.go_on(2, used=0)
    assert one.watts == 50_000


@pytest.mark.parametrize(("full", "order"), [(1, 9000), (0, -9000)])
def test_it_stops_when_it_is_full_or_empty(full: float, order: int) -> None:
    one = battery(full)
    one.hear(order, 60, now=0)
    one.go_on(1, used=90_000)
    assert one.watts == 0


def test_its_controller_reports_and_obeys(monkeypatch: pytest.MonkeyPatch) -> None:
    said = []

    class Controller(Meter):
        def send(self, body: Any) -> Any:
            said.append(body)
            if len(said) == 1:
                raise OSError
            return {"watts": 7000, "seconds": 60}

    monkeypatch.setattr("chargeweave_simulator.battery.REPORTS_EVERY", 0)
    one = Battery(kwh=100, kw=50, full=0.425)

    async def scenario() -> None:
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(3.5):
                await run(one, Controller("", ""), lambda: 0, lost_answers=0)

    asyncio.run(scenario())
    assert said[0] == {"percent": 42.5, "watts": 0}
    assert said[-1]["watts"] == 7000
    assert one.watts == 7000


def test_the_city_has_batteries_at_offices_and_depots() -> None:
    city = read(SCENARIO)
    found = add_batteries(city.sites(), city.seed)
    assert {name.rpartition(" ")[0] for name in found} == {"Office park", "Van depot"}
    assert all(0.2 <= one.full <= 0.8 for one in found.values())
