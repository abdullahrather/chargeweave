# Interoperability tests

Chargeweave's own simulator comes from the same hands as the server, so both could misread the protocol in the same way. These tests use charger programs that others wrote, unchanged and without any special handling in Chargeweave.

| Program | Protocol | Licence |
|---|---|---|
| [EVerest](https://github.com/EVerest/EVerest), the software of real chargers, with the power electronics, the meter, the cable and the car simulated | OCPP 1.6, 2.0.1 and 2.1 | Apache-2.0 |
| [Solidstudio's virtual charge point](https://github.com/solidstudiosh/ocpp-virtual-charge-point) | OCPP 1.6 and 2.0.1 | Apache-2.0 |

Each test adds a station, starts the program with its identity and password and goes through a whole charging session: the station comes online, a start command is accepted, energy arrives, a stop command is accepted, and exactly one finished session is left. EVerest also takes the list of cards that it may let charge without a connection. And its car takes no more than the circuit has to give: 10 A from each phase at first, then all it wants, then 8 A.

EVerest is also tried with Plug and Charge, over OCPP 2.1 and ISO 15118-2: the station takes the root and asks for a certificate, the simulated car is given a contract and pays with it, and once that contract has been renewed, the car with the old one is turned away. Car and station share their folder of certificates there, so it isn't shown that a car gets the root of the stations. EVerest 2025.10 sometimes crashes when it takes its first certificate, so the test starts it again after that.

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

## Roaming with the OCPI of others

[IZIVIA's OCPI toolkit](https://github.com/IZIVIA/ocpi-toolkit) (MIT) is a library for networks that speak OCPI 2.2.1. [`ocpi-toolkit/`](ocpi-toolkit) is a small network around it, with one driver and one station. The toolkit is unchanged: it registers, reads and writes all messages, and checks those that come from Chargeweave. The program adds only HTTP, a memory and what the driver and the station do.

- **They register with us:** they learn of the site, its price and the state of its charging point. Their driver's card is shown at our station, and they are asked whether it may charge. Then their app starts and stops a second session. Both bills arrive with the right amount. They read everything once more in pages, and ask about our cards.
- **We register with them:** we see their station and its price, start and stop a session there for our card, and find nothing wrong with the bill.

At the end, the toolkit must not have refused a single message.

```bash
docker compose up -d --build
docker build -t chargeweave-interop-ocpi-toolkit interop/ocpi-toolkit
node --test interop/ocpi-toolkit.test.ts
```

It runs every night, and on pull requests that change roaming. OCPI 2.3.0 was only tried between two servers of Chargeweave, because the toolkit doesn't speak it. Neither was tried with a network in operation.

## A program with the SDK

`sdk.test.ts` makes an API key and uses it with the [SDK](../sdk/README.md) as a program would: it reads sites, and is refused what its role may not do. It needs the Docker Compose set-up and runs on every pull request.

```bash
node --test interop/sdk.test.ts
```

## Signing in with Keycloak

`keycloak.yaml` adds [Keycloak](https://www.keycloak.org) (Apache-2.0), where an organisation could keep its people's accounts. A browser sets single sign-on up and tries it, and somebody who has never been in Chargeweave signs in there and is a member. Then the organisation lets people in only that way, and a session with a password isn't enough any more. The same is tried with SAML, without the last step. Only the DNS record that shows whose domain it is isn't real: the test tells the database that it was found.

```bash
docker compose -f compose.yaml -f interop/keycloak.yaml up -d --build
cd web && npm ci && npm run build && npm start
```

and next to it, in `web/`:

```bash
KEYCLOAK_URL=http://keycloak.localhost:8480 npx playwright test sso
```

It runs every night, and on pull requests that change how people sign in.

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

## Questions nobody thought of

[`fuzz.py`](fuzz.py) lets [Schemathesis](https://schemathesis.io) (MIT) ask the API whatever its contract allows, and much that it doesn't: empty and endless texts, impossible dates, wrong types. No request may end in an error of the server's own. It makes an organisation for itself, so use it only with a server for trying things out. The few requests that would end the run, such as deleting the organisation, are left out.

```bash
docker compose up -d --build server mailpit
python3 interop/fuzz.py --seconds 300
```

It runs every week, together with a scan of the images for known holes. [What else is checked](../docs/security.md#how-it-is-checked)

## What they don't show

These are programs, not physical chargers. Chargeweave has not been tested with physical chargers yet.
