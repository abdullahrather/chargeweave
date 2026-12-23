import random

import pytest

from chargeweave_simulator.car import MODELS, Car, Model, any_car

# Takes the same whatever its battery is like, so that it can be worked out by hand.
PLAIN = Model("Plain", 50_000, 11_000, ((0, 100_000), (100, 100_000)))


def test_alternating_current_goes_through_the_cars_own_charger() -> None:
    car = Car(PLAIN, soc=50)
    assert car.power(22_000, dc=False) == 11_000
    assert car.power(3_700, dc=False) == 3_700
    assert car.charge(3600, 22_000, dc=False) == pytest.approx(11_000)
    # 92 % come out of the charger, and 96 % of that stays in the battery: 9,715 of 50,000 Wh.
    assert car.soc == pytest.approx(50 + 19.43, abs=0.01)


def test_a_fast_charger_goes_around_it() -> None:
    car = Car(PLAIN, soc=20)
    assert car.power(150_000, dc=True) == 100_000
    assert car.power(50_000, dc=True) == 50_000
    assert car.charge(600, 60_000, dc=True) == pytest.approx(10_000)
    assert car.soc == pytest.approx(20 + 19.2)


@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.name)
@pytest.mark.parametrize("seconds", [7, 60, 3600])
def test_it_stops_when_it_has_enough(model: Model, seconds: float) -> None:
    """However often one looks, the meter shows what the battery got and what was lost."""
    car = Car(model, soc=30)
    given = 0.0
    while not car.is_done:
        given += car.charge(seconds, 300_000, dc=True)
    assert car.soc == 80
    assert given == pytest.approx(model.battery_wh * 0.5 / 0.96)
    assert car.power(300_000, dc=True) == 0
    assert car.charge(60, 300_000, dc=True) == 0


def test_a_station_without_power_gives_nothing() -> None:
    car = Car(PLAIN, soc=50)
    assert car.charge(60, 0, dc=False) == 0
    assert car.soc == 50


def minutes(car: Car, offered_w: float = 300_000) -> int:
    for minute in range(10_000):
        if car.is_done:
            return minute
        car.charge(60, offered_w, dc=True)
    raise AssertionError("it never gets there")


def test_the_last_fifth_takes_longer_than_the_rest() -> None:
    [heron] = [model for model in MODELS if model.name == "Heron 77"]
    most = minutes(Car(heron, soc=10))
    assert 20 <= most <= 40  # as real ones of this size
    assert minutes(Car(heron, soc=80, wanted_soc=100)) > most


def test_a_cold_battery_takes_less_until_it_is_warm() -> None:
    [heron] = [model for model in MODELS if model.name == "Heron 77"]
    cold = Car(heron, soc=10, battery_c=-5)
    assert cold.power(300_000, dc=True) < Car(heron, soc=10).power(300_000, dc=True) / 3
    # A slow charger doesn't notice.
    assert cold.power(300_000, dc=False) == 11_000
    before = cold.power(300_000, dc=True)
    cold.charge(1200, 300_000, dc=True, outside_c=-5)
    assert cold.battery_c > 0
    assert cold.power(300_000, dc=True) > before
    assert minutes(Car(heron, soc=10, battery_c=-5)) > 1.5 * minutes(Car(heron, soc=10))


def test_charging_warms_it() -> None:
    car = Car(PLAIN, soc=0, battery_c=20)
    car.charge(600, 90_000, dc=True, outside_c=20)
    # 4 % of 15 kWh is 2.16 MJ, and a degree takes 0.3 MJ. The air takes a little of that back.
    assert car.battery_c == pytest.approx(27.2, abs=0.2)


def test_the_same_seed_brings_the_same_cars() -> None:
    assert any_car(random.Random(4)) == any_car(random.Random(4))
