# Interoperability tests

Chargeweave's own simulator comes from the same hands as the server, so both could misread the protocol in the same way. These tests use charger programs that others wrote, unchanged and without any special handling in Chargeweave.

| Program | Protocol | Licence |
|---|---|---|
| [EVerest](https://github.com/EVerest/EVerest), the software of real chargers, with the power electronics, the meter, the cable and the car simulated | OCPP 1.6 and 2.0.1 | Apache-2.0 |
| [Solidstudio's virtual charge point](https://github.com/solidstudiosh/ocpp-virtual-charge-point) | OCPP 1.6 and 2.0.1 | Apache-2.0 |

Each test adds a station, starts the program with its identity and password and goes through a whole charging session: the station comes online, a start command is accepted, energy arrives, a stop command is accepted, and exactly one finished session is left. EVerest also takes the list of cards that it may let charge without a connection. And its car takes no more than the circuit has to give: 10 A from each phase at first, then all it wants, then 8 A.

## Running them

You need Docker and Node.js 24. From the project's folder:

```bash
docker compose up -d --build
docker build -t chargeweave-interop-solidstudio interop/solidstudio
npm ci --prefix web
node --test interop/chargers.test.ts
```

EVerest is left out unless you ask for it, because its image is a download of 4 GB and takes 20 GB on the disk:

```bash
EVEREST=1 node --test interop/chargers.test.ts
```

On GitHub, Solidstudio's program runs on every pull request, and EVerest every night.

## Roaming between two servers

`roaming.yaml` adds a second Chargeweave with a database and a key of its own. The two share nothing but the network, and talk OCPI 2.3.0. One has a station, which the test plays itself, the other has a card. The second one sees the station with its price. The card charges there twice, once shown at the station and once started and stopped from afar, and both bills have the right amount.

```bash
docker compose -f compose.yaml -f interop/roaming.yaml up -d --build
node --test interop/roaming.test.ts
```

It runs on every pull request. Both sides come from the same hands, so it finds what goes wrong between servers, not what both misread.

## The apps on a device

[`app/`](app) tries the [app for drivers](../app/README.md) on an Android emulator, with [Maestro](https://maestro.dev): somebody finds a site, pays, charges, closes the app in between, stops and gets the receipt. The website, the servers and the payment page are the real ones; the station is a small program, and the payment page belongs to the pretended Stripe. GitHub does this after each build of the app and keeps the pictures for seven days.

```bash
node interop/app/station.ts &              # the sites, and a station that charges whoever has paid
interop/app/run.sh app-release.apk pictures
```

[`technician/`](technician) does the same with the [app for technicians](../technician/README.md): somebody signs in, loses the connection, does the work, closes the app, and gets the connection back. Then it asks the server whether everything arrived once and in order.

```bash
interop/technician/run.sh app-release.apk pictures
```

## What they don't show

These are programs, not physical chargers. Chargeweave has not been tested with physical chargers yet.
