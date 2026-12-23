"""Cars and their batteries."""

import random
from dataclasses import dataclass


@dataclass
class Car:
    battery_wh: float
    soc: float  # how full the battery is, in percent
    max_w: float
    wanted_soc: float = 80

    @property
    def is_done(self) -> bool:
        return self.soc >= self.wanted_soc

    def power(self, offered_w: float) -> float:
        """What the car takes. Above 80 % it takes less and less, as real ones do."""
        if self.is_done:
            return 0
        slower = 1 if self.soc <= 80 else 1 - 0.9 * (self.soc - 80) / 20
        return min(offered_w, self.max_w * slower)

    def charge(self, seconds: float, offered_w: float) -> float:
        """Charges for a while. Returns the energy in Wh."""
        missing = self.battery_wh * max(0, self.wanted_soc - self.soc) / 100
        energy = min(self.power(offered_w) * seconds / 3600, missing)
        self.soc += energy / self.battery_wh * 100
        return energy


def any_car(chance: random.Random) -> Car:
    return Car(
        battery_wh=chance.choice([39_000, 52_000, 58_000, 77_000, 82_000]),
        soc=round(chance.uniform(8, 55), 1),
        max_w=chance.choice([7_400, 11_000, 11_000, 22_000]),
        wanted_soc=chance.choice([80, 80, 100]),
    )
