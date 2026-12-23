import random

import pytest

from chargeweave_simulator.car import Car, any_car


def test_a_car_takes_what_it_can_and_stops_when_it_has_enough() -> None:
    car = Car(battery_wh=50_000, soc=50, max_w=11_000)
    assert car.charge(3600, offered_w=22_000) == 11_000
    assert car.soc == pytest.approx(72)
    assert car.power(offered_w=3_700) == 3_700
    assert car.charge(3600, offered_w=22_000) == pytest.approx(4_000)
    assert car.soc == pytest.approx(80)
    assert car.is_done
    assert car.power(22_000) == 0


def test_a_full_battery_charges_slowly() -> None:
    car = Car(battery_wh=50_000, soc=90, max_w=10_000, wanted_soc=100)
    assert car.power(22_000) == pytest.approx(5_500)
    for _ in range(10_000):
        car.charge(60, 22_000)
    assert car.is_done


def test_the_same_seed_brings_the_same_cars() -> None:
    assert any_car(random.Random(4)) == any_car(random.Random(4))
