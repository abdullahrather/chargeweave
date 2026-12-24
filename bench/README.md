# Is the optimiser worth it?

Electricity costs something else every quarter of an hour. The optimiser works out when each car at a site should charge, so that it costs little and everyone leaves with enough. This compares it with simpler rules on simulated cars and real prices.

In four weeks that nothing was tuned on, a kWh cost **26.6 % less** at the exchange than when all cars charge at once and share what there is. Most of that comes from waiting for cheap hours at all: a simple rule already saves 24.1 %.

## Results

2,998 cars at homes, offices and depots, in one week each of January, April, July and October 2026:

| Rule | Price of a kWh | Compared with equal shares | Cars that left short | Starts per car |
|---|---|---|---|---|
| Equal shares: everyone at once, as load management does today | 12.22 ct | | 207 | 1.2 |
| Cheapest quarters first, ready 90 minutes early | 9.27 ct | −24.1 % | 186 | 2.9 |
| **Optimiser, ready 45 minutes early** | **8.98 ct** | **−26.6 %** | **195** | **1.7** |
| Cheapest quarters first, without a reserve | 8.56 ct | −30.0 % | 1,153 | 3.0 |

- **The last rule is the cheapest, and no good:** more than a third of the cars leave without what they wanted.
- **The exchange price is only a part of the bill.** With 15 ct per kWh on top for the grid, taxes and everything else, the optimiser saves 11.9 % and the simple rule 10.8 %.
- **No limit was exceeded,** neither by what cars were told to take nor by any plan for the hours ahead. Code that the optimiser doesn't share checks that.
- **Waiting switches cars on and off,** so the optimiser only stops one that is charging if that saves at least a cent.

| Optimiser compared with equal shares | Cars | Price of a kWh | Left short, equal shares | Left short, optimiser |
|---|---|---|---|---|
| Homes | 1,702 | −21.2 % | 199 | 159 |
| Offices | 900 | −41.7 % | 8 | 34 |
| Depots | 396 | −22.2 % | 0 | 2 |

At offices and depots a few more cars leave short than with equal shares, but they lack less: 35 kWh together instead of 81. At homes fewer do.

## How it is measured

- **Prices:** German day-ahead prices for every quarter of an hour, from the Bundesnetzagentur. The rules only know what was published at that moment: tomorrow's from 13:00 on. For later quarters they expect the mean of the seven days before.
- **Cars and buildings** are those of the [simulator](../simulator/README.md#a-whole-city), at the 16 homes, 5 offices and 2 depots of its city, with their limits. At depots any van comes, not the same ones every day; those are [compared on their own](#vans-that-have-to-be-ready). Cars charge slower as they get full.
- **Drivers** say how much they need and when they leave, and are up to half an hour wrong about that, either way.
- **Every rule only proposes,** as the server's planner does. What the cars get is decided by the server's load management every five minutes, the same code as in operation.
- **A car leaves short** if it lacks more than 0.5 kWh of what it wanted.
- **The reserve** was found on four other weeks with other cars. For both rules it is the shortest, in steps of 15 minutes, with which no more cars left short than with equal shares. On those weeks the optimiser saved 16.3 %, the simple rule 15.2 %.

What counts as success was written down before the first run: at least 10 % cheaper than equal shares, cheaper than the simple rule, no more cars short, and no limit exceeded. One thing was added after tuning, before the four weeks were looked at: that the simple rule gets a reserve too. Without one it was cheaper than the optimiser on the tuning weeks as well, by leaving 1,264 of 2,880 cars short.

**One thing changed after the four weeks were looked at.** The first version cost 8.96 ct with 192 cars short, but let cars that cost the same take turns: on the tuning weeks vans were switched on about ten times a night. That a stop has to save a cent was then chosen on those weeks too, and the four weeks were run once more. With it a reserve of 30 minutes would do as well by the rule above. It stayed at 45, to change nothing else.

## What it doesn't show

- **Nothing was measured at real stations.** Cars, drivers and buildings are simulated, and real drivers may be wrong by more than half an hour, or say nothing.
- **Four weeks aren't a year,** and other years have other prices. The saving was between 18.6 % in January and 47.7 % in April.
- **The exchange price is what a supplier pays,** not what a site pays. It matters to those whose contract follows it.
- **Shops and fast chargers are left out.** Nobody there has time to wait.
- **Cars are known from the start.** The server lets a new car charge for a few minutes first, to see what it takes.
- **Solar power and batteries** are only in the comparisons below.

## With a solar roof

The same four weeks at the 16 homes with 20 kW of panels each and the 5 offices with 60 kW. A kWh from the grid costs 15 ct on top of the exchange price here, and one from the roof what it would have earned, 8 ct.

| Rule | Price of a kWh | Compared with equal shares | From the roof | Cars that left short |
|---|---|---|---|---|
| Equal shares | 26.17 ct | | 5 % | 180 |
| Cheapest quarters first, ready 90 minutes early | 23.08 ct | −11.8 % | 6 % | 168 |
| Optimiser that doesn't know of the roof | 22.71 ct | −13.2 % | 6 % | 159 |
| **Optimiser** | **22.65 ct** | **−13.5 %** | **7 %** | **159** |

**Knowing of the roof adds little:** when the sun shines, electricity is cheap at the exchange too, so cars charge then anyway. It shows in summer, with 17 % from the roof instead of 15 % in July. Nothing was tuned for this, and it wasn't part of what counted as success. What will be left over is expected to be the mean of the seven days before at the same time. The weather is made up, with bright and dull days.

## With a battery

The same weeks at the 5 offices, with 60 kWh and 30 kW each and the solar roof from above, and at the 2 depots, with 100 kWh and 50 kW. What counts is what the site pays more than without cars and battery, spread over the kWh that the cars got.

| Rule | Offices | Depots | Together | Compared with equal shares |
|---|---|---|---|---|
| Equal shares, battery not used | 26.68 ct | 29.57 ct | 28.08 ct | |
| Cheapest quarters first, battery not used | 21.91 ct | 26.44 ct | 24.10 ct | −14.2 % |
| Optimiser, battery not used | 21.13 ct | 26.34 ct | 23.65 ct | −15.8 % |
| **Optimiser** | **17.58 ct** | **25.37 ct** | **21.35 ct** | **−24.0 %** |

- **Most of it comes from the building,** not from the cars: the battery also saves what lights and lifts would have cost in the evening. Depots have no building here and charge at night, when electricity is cheap anyway, so it does little there.
- **Wear isn't in the prices.** The batteries gave 8,277 kWh and saved 1,045 €. At the 4 ct for each kWh that the optimiser expects them to age, 714 € remain, for all seven sites in the four weeks. That is before anybody has paid for a battery.
- They begin empty, and what is left in them at the end counts for nothing. 5 % is lost when they are charged and again when they give power. No limit was exceeded.

## Vans that have to be ready

At the two depots each of the 20 vans now has a timetable. It leaves between 5:30 and 8:30, comes back after 7 to 12 hours with what its route has left in the battery, and has to be 80 to 100 % full the next morning. If it wasn't, it lacks that the next evening too. The question is how small a depot's connection to the grid may be, in percent of what all its charging points could take at once.

Vans that left short, of 420 departures in the four weeks, and the kWh they lacked together:

| Connection | Equal shares | Cheapest quarters first | Optimiser | **Optimiser, and who would be short comes first** | At least missing |
|---|---|---|---|---|---|
| 35 %, as in the city | 0 | 0 | 0 | **0** | 0 kWh |
| 20 % | 0 | 127 (893 kWh) | 0 | **0** | 0 kWh |
| 15 % | 34 (208 kWh) | 254 (3,573 kWh) | 0 | **0** | 0 kWh |
| 12 % | 105 (1,469 kWh) | 338 (6,816 kWh) | 90 (156 kWh) | **76 (206 kWh)** | 0 kWh |
| 10 % | 170 (3,048 kWh) | 383 (9,449 kWh) | 241 (1,394 kWh) | **226 (1,389 kWh)** | 708 kWh |

- **Down to 15 % every van was ready,** and a kWh cost 29 to 46 % less at the exchange than with equal shares.
- **Below that the planner isn't good enough.** At 12 % all vans could have been ready. The likely reason: it only plans for those that are plugged in, so it lets the first ones wait for cheap hours that the later ones then need too.
- **Letting some come first helps less than expected.** At 12 and 10 % a few more vans are ready, but others lack more for it, and cars are switched on and off more often: 4.3 and 11.6 times a night instead of about 2.
- **"At least missing"** is worked out afterwards, for the last rule, by code that shares nothing with the planner. It knows every arrival in advance and lets vans charge as fast until they are full, so it is a little less than what was really possible.
- No limit was exceeded.

What counts was written down before the first run: every van that could be ready is at the city's depots, with smaller connections no more than a tenth or 5 kWh a week is missing beyond what has to be, and no limit is exceeded. **The second one fails at 12 and 10 %.** One thing was changed on the four weeks for tuning: the server now expects 15 % of losses between the meter and the battery instead of 10, because vans were left a little short. The four weeks above were then run once.

## Run it

```sh
cd bench
uv run chargeweave-bench            # the weeks for tuning, about a minute and a half on 24 cores
uv run chargeweave-bench --judge    # the four weeks above
uv run chargeweave-bench --judge --more solar
uv run chargeweave-bench --judge --more battery
uv run chargeweave-bench --judge --more vans
```

The same version gives the same numbers every time.

## Sources and licence

Prices in `src/chargeweave_bench/data/prices.csv`: [Bundesnetzagentur | SMARD.de](https://www.smard.de), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), only the weeks that are compared. `uv run python -m chargeweave_bench.prices` fetches them again. The code is under [AGPL-3.0](../LICENSE), like the server.
