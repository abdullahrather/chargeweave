"""Cars and their batteries.

The models are made up. Their numbers are of the size real cars have, but of no real one.
"""

import random
from dataclasses import dataclass
from itertools import pairwise

# Points of a line, from left to right.
type Line = tuple[tuple[float, float], ...]

# What the battery stores of the power that reaches it. The rest warms it.
STORED = 0.96
# What the car's own charger makes of alternating current. A fast charger is not in the car, and
# its meter comes after it.
CONVERTED = 0.92
# A battery weighs about 6 kg for each kWh, and takes 1,000 J to warm a kilogram by a degree.
JOULES_PER_DEGREE_AND_WH = 6.0
# Between a phase and neutral.
VOLTS = 230
# A car's own charger takes at least this much from each phase, or nothing.
LEAST_AMPS = 6
# How fast the battery gets as cold or warm as the air: two thirds of the way in this time.
SECONDS_TO_COOL = 8 * 3600
# What it takes by its temperature, as a share of what it could.
BY_TEMPERATURE: Line = ((-15, 0.1), (0, 0.35), (10, 0.65), (25, 1), (45, 1), (55, 0.4))
# Empty enough for no car to give anything back.
EMPTY = 5.0
# Short enough for power and temperature to stay about the same.
STEP = 60.0


@dataclass(frozen=True)
class Model:
    name: str
    battery_wh: float
    # The car's own charger, for alternating current.
    ac_w: float
    # What the battery takes by how full it is, in percent.
    curve: Line

    @property
    def phases(self) -> int:
        """How many phases the car's own charger uses."""
        return 1 if self.ac_w <= 7_400 else 3


VAN = Model("Ox Van 75", 75e3, 11e3, ((0, 80e3), (10, 100e3), (60, 90e3), (80, 45e3), (100, 5e3)))
MODELS = (
    Model("Finch 40", 40e3, 7.4e3, ((0, 40e3), (10, 48e3), (50, 46e3), (80, 25e3), (100, 3e3))),
    Model("Heron 58", 58e3, 11e3, ((0, 90e3), (8, 125e3), (35, 110e3), (80, 48e3), (100, 4e3))),
    Model("Heron 77", 77e3, 11e3, ((0, 110e3), (8, 170e3), (35, 150e3), (80, 62e3), (100, 5e3))),
    Model("Falcon 93", 93e3, 22e3, ((0, 180e3), (8, 260e3), (50, 235e3), (80, 90e3), (100, 6e3))),
    VAN,
)


@dataclass
class Car:
    model: Model
    soc: float  # how full the battery is, in percent
    wanted_soc: float = 80
    battery_c: float = 25

    @property
    def is_done(self) -> bool:
        return self.soc >= self.wanted_soc

    def power(self, offered_w: float, *, dc: bool) -> float:
        """What the car takes from the station."""
        if self.is_done:
            return 0
        battery = height(self.model.curve, self.soc) * height(BY_TEMPERATURE, self.battery_c)
        if dc:
            return min(offered_w, battery)
        return min(offered_w, self.model.ac_w, battery / CONVERTED)

    def charge(self, seconds: float, offered_w: float, *, dc: bool, outside_c: float = 15) -> float:
        """Charges for a while. Returns the energy in Wh that the station gave."""
        given = 0.0
        while seconds > 0 and not self.is_done:
            step = min(seconds, STEP)
            power = self.power(offered_w, dc=dc)
            if power <= 0:
                break
            reaches_battery = power if dc else power * CONVERTED
            missing = self.model.battery_wh * (self.wanted_soc - self.soc) / 100
            # It stops in the middle of a step when it has enough.
            charging = min(step, missing / (reaches_battery * STORED) * 3600)
            given += power * charging / 3600
            stored = reaches_battery * STORED * charging / 3600
            # Without the rest that rounding leaves, or it would never be done.
            done = charging < step
            self.soc = self.wanted_soc if done else self.soc + stored / self.model.battery_wh * 100
            heat = reaches_battery * (1 - STORED) * charging
            self.battery_c += heat / (JOULES_PER_DEGREE_AND_WH * self.model.battery_wh)
            self.battery_c += (outside_c - self.battery_c) * step / SECONDS_TO_COOL
            seconds -= step
        return given

    def gives(self, asked_w: float, *, dc: bool) -> float:
        """What the car gives back when it is asked for so much."""
        if self.soc <= EMPTY:
            return 0
        battery = height(self.model.curve, 50) * height(BY_TEMPERATURE, self.battery_c)
        if dc:
            return min(asked_w, battery)
        return min(asked_w, self.model.ac_w, battery * CONVERTED)

    def give(self, seconds: float, asked_w: float, *, dc: bool) -> float:
        """Gives something back for a while. Returns the energy in Wh that reached the station."""
        # More leaves the battery than arrives.
        through = STORED * (1 if dc else CONVERTED)
        left = self.model.battery_wh * max(self.soc - EMPTY, 0) / 100 * through
        given = min(self.gives(asked_w, dc=dc) * seconds / 3600, left)
        self.soc -= given / through / self.model.battery_wh * 100
        return given


def height(line: Line, x: float) -> float:
    """The height of the line there. It goes on level at both ends."""
    if x <= line[0][0]:
        return line[0][1]
    for (left, low), (right, high) in pairwise(line):
        if x <= right:
            return low + (high - low) * (x - left) / (right - left)
    return line[-1][1]


def any_car(chance: random.Random, outside_c: float = 15) -> Car:
    return Car(
        chance.choice(MODELS),
        soc=round(chance.uniform(8, 55), 1),
        wanted_soc=chance.choice([80, 80, 100]),
        # Driving has warmed it a little.
        battery_c=outside_c + chance.uniform(0, 12),
    )
