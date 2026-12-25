# Chargeweave simulator

Charging stations and cars that exist only on your computer. They speak OCPP 1.6, 2.0.1 and 2.1, so you can try or test a charging network without hardware. The simulator works with any server that takes OCPP over WebSocket with Basic authentication; only the load test needs Chargeweave.

It has its own licence, [Apache-2.0](LICENSE), so you can use it in projects that couldn't use Chargeweave's AGPL-3.0 code. It shares no code with the server.

You need [uv](https://docs.astral.sh/uv/), which installs Python and the libraries.

## One station

Add a station on the website, then run it here with the address, identity and password you were shown:

```sh
export STATION_PASSWORD=…
uv run chargeweave-simulator run ws://localhost:8401/ocpp/<organisation id> CW-1 --cars --speed 60
```

- With `--cars`, cars come, charge and leave by themselves. Their drivers use the cards `SIM-1`, `SIM-2` and `SIM-3`, or those you name with `--card`. Add them on the website, or allow unknown cards in the organisation's settings; otherwise the station turns the cars away. Without `--cars`, a car comes when somebody starts charging from the website.
- `--kilowatts 150` makes it a fast charger: above 43 kW it gives direct current, which goes straight into the battery.
- `--outside -5` is a cold day, on which fast charging takes longer.
- `--speed 60` fills batteries 60 times as fast. The power it reports stays that of the real car.
- With `--trouble`, the connection breaks now and then, one answer in ten gets lost so that the station repeats itself, and its clock is wrong until the server tells the time.
- With `--version 2.1 --both-ways`, cars can give something back, down to 5 % of their battery, when the server allows it for their card and asks for it.
- `--version 1.6` speaks the older OCPP. `--messages` shows every message. `--seed 4` always brings the same cars.

Each car has a battery size, a charger of its own for alternating current, and a curve that says what the battery takes at which level. A cold battery takes less and gets warmer while it charges, and about a tenth of the energy from a slow charger is lost on the way. The models are made up, with numbers of the size real cars have. The station does what the server asks: start, stop, unlock, restart and change availability. When the connection breaks, it connects again with growing pauses and then sends what the server hasn't answered, in order. It keeps the list of cards the server gives it: without a connection, only those may charge.

Stations keep the limits that the server sets for them as a `TxDefaultProfile`: the one with the highest stack level counts until it runs out, also without a connection and for the next car. A car that uses one phase only takes from one, no car charges with less than 6 A, and the meter says what is taken from each phase.

A charging point can be kept for a card: others are turned away, and the reservation ends when its card charges, when it is cancelled or when its time is over.

When the server has new firmware for a station, it says that it loads and installs it, and starts again with the version in the file's name: `1.1` for `…/simulator-1.1.bin`. Nothing is really loaded. As it happens with real stations, its settings are then back to what they were at first.

With OCPP 2.0.1 and 2.1, a station takes roots for ISO 15118, asks for a certificate of its own when the server wants it to, and only takes one that is for its key, is in date and leads up to a root it has. It keeps them until it is stopped. The simulated cars don't look at them.

The server can change two settings, how often it says that it is there and how often it reports readings. The station keeps the values but doesn't follow them; the options below decide that.

It doesn't simulate limits that change by the time of day yet.

## A whole city

```sh
export CHARGEWEAVE_EMAIL=… CHARGEWEAVE_PASSWORD=…
uv run chargeweave-simulator city <organisation id>
```

This brings an organisation to life at real speed: 100 stations at 33 sites in and around Hannover, all of them made up. Cars charge at home overnight, fill the office car parks in the morning, stop at shops for half an hour and at the motorway until they have enough, and vans come back to their depots in the evening. It begins in the middle of the day: cars that are already there are reported late, with their curves so far, as a real station does after a time without a connection.

- Ctrl+C ends it: the cars leave, and the server hears of it. The sites, stations and cards stay, and the next run finds them again and gives the stations new passwords. `--remove` takes them away again, with the sessions at these stations.
- `--at 2027-01-08T17:30` behaves as if it were Friday evening. The server is still told the real time.
- `--size 10` has ten times as many sites.
- Homes, offices and depots tell the server how long cars usually stay and what they need, so with the planner running they wait for cheap electricity.
- Homes and offices have solar panels. They follow the sun over Hannover and clouds that are made up, so try `--at` a day in June. The building's meter goes below zero when more comes from the roof than it takes.
- Depots have a van for each charging point, with a card, a timetable and a route of its own. It comes back with what the route has left in its battery. The vans are added as vehicles, and the stations are put on the site's plan. `--at 2027-01-07T21:30` shows a depot in the evening, whatever time it is: the timetables are moved along.
- Drivers pay by two price lists: one with a cheaper price at night, and one for fast charging with a price for standing there too long. They count from the moment they are added, so cars that came before cost nothing.
- At shops and on the motorway some drivers have no card. They scan the code on the station and pay with a card of their bank, as real guests do, but only with the stand-in for Stripe. If the station has no connection just then, they drive on. For this the run lets guests pay at these sites, and if the organisation has no details for its invoices yet, it enters made-up ones.
- Offices and depots have a battery. Its controller reports every ten seconds and does what the server says, unless that would feed the grid.
- Things go wrong now and then: a charging point breaks down and is repaired some hours later, all stations of an area lose their signal for a while, answers get lost. The scenario says how often.
- Each site has a limit for what it takes from the grid, well below what all its cars could use at once, and its stations are wired to a circuit with that limit. The run adds up what the cars really take on each phase, every second. At homes, offices and shops the building takes power too, now more, now less, and its meter reports that every ten seconds.
- `--check --seconds 1800` ends after half an hour and then compares every session and reading with the server's, as [described below](#does-the-server-get-it-right). It also says how full the fullest phase of any site was, and fails if one ever carried more than its limit. Only when a building suddenly takes more, the cars have 30 seconds to make room. What happens while a station or the building's meter has no connection is counted on its own, because then nobody can tell the cars to take less. Start with a new city (`--remove` deletes the old one): the stations of the last run are gone, and with them the limits that the server still knows of.
- `--cut 0.2` cuts the connections of a fifth of the stations for a minute, halfway through the `--seconds`.
- `--scenario` takes a file of your own. [hannover.toml](src/chargeweave_simulator/hannover.toml) explains what goes into one. The same file is always the same city: the same sites, and on the same day the same cars and the same faults at the same times. It starts one process for every 700 stations.

## Thousands of stations

```sh
export CHARGEWEAVE_EMAIL=… CHARGEWEAVE_PASSWORD=…
uv run chargeweave-simulator load <organisation id> --stations 5000
```

This adds stations to one of your organisations, half of them with each version of OCPP, connects them, lets a fifth of them charge, prints how fast the server answered, and removes the stations and its card again. Don't run it against a network that real people use.

## Does the server get it right?

```sh
uv run chargeweave-simulator check <organisation id> --stations 10 --seconds 60
```

This runs stations with trouble and writes down what really happened at each of them. When all reports have arrived, it asks Chargeweave for every session and every meter reading and compares: start, end, energy, card, reason, and the whole curve. For sessions with a price it also works out its own bill from its own meter, with code of its own, and compares every line with the server's to the cent, and the total with the ledger. What a guest paid has to be what the session costs, or at most what was reserved. It prints what differs and exits with 1, or removes the stations again. Restart the gateway while it runs to make it harder. `--seed` brings the same cars and trouble again, though the network's timing still varies. A driver with a card nobody added is always among them and must not get to charge.

It signs in like the load test does, and the organisation has to refuse unknown cards.

## Does new firmware reach every station?

```sh
uv run chargeweave-simulator update <organisation id> --stations 30 --bad 3
```

This adds stations, three of which can't take new firmware: one refuses it, one can't load it, one can't install it. It starts a campaign in three waves, lets it go on whenever failures have paused it, and in the end compares each station with what Chargeweave says about it.

Before that it has Chargeweave change two settings at every station. The update makes the stations forget them, so Chargeweave has to notice and, when told to, set them back. All of it takes about a minute.

## Checks

```sh
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
```

The tests talk to a small server that is written without the OCPP library, so that it can't repeat the library's mistakes.
