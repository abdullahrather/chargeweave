# <picture><source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg"><img src="brand/logo.svg" width="40" alt=""></picture> Chargeweave

[![CI](https://github.com/abdullahrather/chargeweave/actions/workflows/ci.yml/badge.svg)](https://github.com/abdullahrather/chargeweave/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/abdullahrather/chargeweave)](https://github.com/abdullahrather/chargeweave/releases)
[![Documentation](https://img.shields.io/badge/docs-guides%20and%20results-2350F0)](https://abdullahrather.github.io/chargeweave/)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/abdullahrather/chargeweave)](https://github.com/abdullahrather/chargeweave/commits/main)

![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

An open-source platform for running electric-car charging networks: from the messages a charger sends to the invoice a driver gets, with an energy engine that decides how much power each car gets and when.

**Status:** every planned part is built and tested, but only with simulated stations and cars, and on one computer. It has never run a real network, and no physical charger has been connected yet. Try it with your own stations before you rely on it. What it does:

- **Accounts:** sign up, confirm the email address, sign in and out, and reset a forgotten password, with designed emails in English and German. Passwords are hashed with Argon2id, only hashes of session and email tokens are stored, tries are rate limited, and no answer says whether an address has an account.
- **Passkeys:** sign in on the website with a fingerprint, a face or a PIN, without typing an address or a password. The device always checks who is there, and a passkey only works on the real website. Adding or deleting one needs the password or a passkey from the last ten minutes and is reported by email. The technician app can't use passkeys.
- **Single sign-on:** members of an organisation can sign in with the accounts it already has, over OpenID Connect or SAML 2.0. An owner names the domains of its addresses, shows with a DNS record that they are its own, and enters the provider. New people get the role that was chosen for them, or need an invitation. Members can be let in only this way; owners keep their password in case the provider fails. A session lasts 12 hours. Tried with Keycloak, not with Microsoft, Okta or Google yet. With SAML, only sign-ins that began here are taken, requests aren't signed, and encrypted assertions and name IDs that change each time are refused. It works in the technician app too, which hasn't been tried on a device yet.
- **Members from the provider:** with SCIM 2.0, the provider says who the members of an organisation are and which role they have. Whoever is switched off there is no member any more, and their sessions with single sign-on end at once. Only addresses in the organisation's own domains get in, nobody becomes an owner that way, and the last owner stays. There are only users, no groups; the role comes from the attribute `roles`. Tried with the checks of [scim2-tester](https://github.com/python-scim/scim2-tester), not with Microsoft or Okta yet.
- **Organisations:** create one, switch between them, invite people by email, and give them a role (owner, operator, technician or viewer). Technicians work on tickets, tell stations what to do and read their messages, but see no prices, revenue, cards or vehicles. An organisation can also make roles of its own from 14 permissions, such as one for accounting. Nobody can give out, or take from others, more than they may do themselves. Owners manage members and read an audit log of who did what, which the server can add to but not change. An organisation always keeps at least one owner.
- **API keys:** a program uses the API with a key that has a role, like a member. A key always ends after at most a year, stops at once when it is deleted, and never manages members, roles or other keys. The audit log says which key did something. The server keeps only a hash of it.
- **Webhooks:** an organisation's programs are told when a session starts, ends or has its cost, and about alarms, tickets and invoices. The message is written in the same transaction as what happened, so none is lost and none is sent for something that didn't happen. It holds only ids and is signed as in [Standard Webhooks](https://www.standardwebhooks.com). It is sent again for three days until the program takes it; the page shows every try and sends one again by hand. Addresses inside the server's own network are refused. The [SDK](sdk/README.md) for TypeScript and JavaScript checks the signature, and has a method for every operation of the API.
- **Organisations kept apart by the database:** PostgreSQL's row-level security shows the server only the rows of the organisation a request is for, so a query that forgets to filter returns nothing of the others. Tests try to cross over on every table and every route.
- **Sites and charging stations:** owners and operators add them, and each station gets a password that is shown once. Their pages change by themselves within a second or two when something happens: which charging points are free, charging or out of order, and each car's energy, power and battery. A map shows the same by site, with a list beside it.
- **Stations connect** over OCPP 1.6, 2.0.1 and 2.1. The gateway checks their password, notes what they are and whether they are online, and follows the state of every connector. Each message except heartbeats is saved as it was sent before anything is done with it, and kept for 30 days. One gateway process held 5,000 simulated stations, and the website stays quick with all of them in one organisation. Tested with simulators and [charger software written by others](interop/README.md), EVerest among it, not yet with physical chargers.
- **Several gateways side by side:** when one crashes, its stations go to another, and what they report meanwhile isn't lost. In a test with 5,000 simulated stations, 1,000 of them lost their connection at once and one of two gateways was killed. Afterwards all 4,318 sessions, 92,992 readings and 86,677.814 kWh matched the stations' own records ([how that was measured](docs/load-test.md)). No station gets a command twice or from a gateway it has left.
- **Alarms** when a station isn't connected, is faulty or goes unused for days. They close by themselves, a whole site without connection is one alarm instead of one per station, and those nobody takes care of are emailed. Owners decide when, and everyone can turn their emails off.
- **Tickets** for work at the stations: repairs, maintenance and installations, made from an alarm or by hand, with a priority, a day they are due and the person who does it, who gets an email. Each keeps its story of notes and changes, which nobody can change afterwards. When its alarm is over, the ticket says so but stays open until someone is done.
- **Checklists** for that work: steps to check, readings with their unit, and notes, each required or not. A ticket gets its own copy, says who answered what, and can't be done while a required answer is missing. After that its answers stay as they are, unless someone opens the ticket again.
- **Photos** of what was found and done, on a ticket or on a step of its checklist, which can also ask for one. The browser makes them smaller before sending, and one that got no answer is sent again without being there twice. Only the picture is kept, not where or with what phone it was taken.
- **Spare parts:** which there are, how many are in which store or van, and which are running out. A count isn't typed over: it is the sum of what arrived, moved, was used or was counted, each with who and when. A part used on a ticket is always written down, even if the van should have been empty; the list then asks for a new count.
- **Cards** decide who may charge: add them, let them expire, block them. An organisation can also let every card charge. Stations that support it keep the list themselves, so known cards still work when the connection is down.
- **Vehicles** of your own fleet, each with its cards, its battery size and the site where it usually charges. You see which ones are charging and how full they are. A session keeps the vehicle it was for, also when the card moves to another one later. A **timetable** says when a vehicle leaves on each day and how full it has to be, and charging is [planned](docs/planning.md) for that. A **board of departures** shows for each site who will have enough, by when, and who won't. A vehicle that won't becomes an alarm two hours before it leaves, or whenever you say. In four simulated weeks at two depots, every van was ready with less than half of the grid connection they have, and a kWh cost 29 to 46 % less at the exchange than when all charge at once ([how that was measured, and where it fails](bench/README.md#vans-that-have-to-be-ready)).
- **Charging sessions** from all these versions of OCPP: when a car charged, how much it got, the power right now and how full the battery is. Reports that come late, twice or in the wrong order don't change the result, and a session with gaps says so. A [check](simulator/README.md#does-the-server-get-it-right) compares every session and reading with the records of simulated stations that lose their connection, repeat themselves and have a wrong clock. Each shows the card it was started with, or who pressed start on the website. A page per session draws its power, energy and battery level over time. What a car gives back is counted and shown apart; nothing is paid for it, and nothing is taken off the bill.
- **Commands to stations:** owners and operators start and stop charging, unlock a cable, restart a station or take it out of service, and see what the station answered. A command is sent at most once, and not at all when it is older than 30 seconds. A charging point can be **reserved** for a card until a time: the station turns everyone else away, and says so if it can't. Many stations can be told the same at once: ten at a time, with the answer of each, and a button to stop half-way.
- **New firmware** for all stations of a model, in waves: a few get it first, and the next wave only follows after a while without trouble. Each station waits until nobody charges there, never more than half of a site is updated at once, and too many failures pause it all until someone has looked. A station only counts as updated once it has restarted and says that it has the new version. A [check](simulator/README.md) gives simulated stations new firmware, some of which fail, and compares what the server says with the stations. Signed firmware isn't supported yet.
- **Settings that drift:** say what a setting should be at all stations of a model, such as how often they report. The server asks each station whenever it connects, because updates and repairs are when settings get lost, and every six hours. It shows which stations differ, and what they have instead. Nothing is changed by itself: owners and operators have one station set back, or all of them, and see what it answered. A station that is away gets it once it is back. Only the settings on the list are asked for, never passwords. In OCPP 2.0.1, settings of a single charging point aren't supported yet.
- **Uptime** of every charging point, site and month. Each time that a station is offline, or that it or one of its connectors reports a fault or is unavailable, is noted by the database itself, and the server can only read that. So every figure can be traced to what the stations reported, as a list or a CSV file. A charging point counts as down while its station is, or while none of its connectors can be used. Planned maintenance is kept apart, and because it can only be planned ahead, a bad month can't be made to look better afterwards. A station that is deleted takes its history with it.
- **Site plan:** put the stations of a site where they really are, by dragging, by choosing a square or with the keyboard. The plan then shows live what goes on at each charging point: which vehicle, how full its battery is, and what is free, reserved or broken.
- **Load management:** cars share what the fuses of a site allow. Owners and operators say how big each circuit is and how the stations are wired to it, and the server gives every car an equal share, phase by phase. Those that would otherwise [leave without enough](docs/planning.md#who-comes-first) come first. When there isn't enough for everyone, cars take turns, because none charges with less than 6 A. Every limit runs out by itself, and what a station falls back to is small enough for all of them to charge at once, so the fuses stay safe when the server, the gateway or the connection is down, as long as the stations do what they agreed to. One that takes more is noticed, and the others get less. [EVerest](interop/README.md) keeps to these limits in both versions of OCPP. If the building's meter [reports what it takes](docs/building-meter.md), the cars get what is left. In a test with 5,000 simulated stations at 1,650 sites, no phase got too much while everything was connected, except at six sites for up to 46 seconds while all stations connected at once ([how that was measured, and what happens without a connection](docs/load-test.md)). A page per site shows what each phase carries right now, what it could carry if every car took all it may, and which stations don't keep to their limit.
- **Electricity prices:** what a kWh costs at the German exchange in every quarter of an hour of today and tomorrow, and the cheapest hour ahead. The server gets them from [SMARD.de](https://www.smard.de) (Bundesnetzagentur, CC BY 4.0) as soon as they are published, which needs no account. Without them everything else goes on.
- **Price lists for drivers:** a price per kWh, per hour of charging, per hour of standing without charging and per start, also only at certain times, on certain days or in certain months. One list counts everywhere, and a site or a station can have another. New prices can start later, and prices that have counted never change. While you write a list, the page works out what a stop would cost.
- **What a session costs:** worked out live while the car charges and written down when it is over, by the prices that counted when it began ([how that works](docs/costs.md)). Every line says when its kilowatt-hours or hours came together. While load management lets a car have nothing, standing there is free. If a station reports something later, the cost is worked out again, and the old result stays visible.
- **Analytics:** energy, charging sessions and how long cars were connected, by day, week or month, for one site or all of them, compared with the same number of days before, with the uptime and, for those who may see it, the revenue from the ledger. A map of the week shows in which hours the most cars are there, a table names the stations with the most energy, and each day can be downloaded as CSV.
- **Demand forecast:** the energy that a site will probably need in each hour of the next seven days, from its own past weeks. Two simple ways are tried on weeks they haven't seen, the closer one is used, and the page says how far off both were.
- **Site planning:** what a site would need if more cars came. The cars of the last four weeks come once more, some of them several times, and the page says how many would drive on or leave short with so many charging points and such a fuse.
- **Questions in your own words:** ask the API how the network is doing, and an AI model looks it up and answers in your language, as it writes. It uses this API's own reading operations with the rights of the person who asks, so nobody learns more from it than they could see anyway, and it can't change anything. Each answer says what was looked up. An organisation has to turn it on first ([what goes to the model](docs/assistant.md)).
- **Why something is wrong:** for an alarm or a ticket, the model reads what the station said, what happened there before and whether others have it too. It writes a report: what is most likely wrong, the messages that show it, what isn't known, and a draft of a ticket for a person to change and save. It can only name messages that it has really been shown.
- **Ledger and revenue:** each result is booked in double entry: what drivers owe, revenue and tax. The database itself refuses bookings that don't add up to zero, and every change. A correction is a new, opposite booking. A page shows what each site earned in each month, and any month can be downloaded as CSV, also with debit and credit for accounting programs.
- **Guests who pay by card:** scan the code on the station, see the price, pay with [Stripe](https://stripe.com) and plug in. An amount is reserved first and only what the session costs is taken. The guest sees the energy and the amount while the car charges and can stop it there. No account and no app needed. On your computer a stand-in answers in place of Stripe, so you can try all of it without money ([how that works](docs/costs.md#guests-at-the-charging-point)).
- **Your own look for guests:** an organisation chooses a colour and a logo. The pages where guests pay, the invoices and the email that brings them then look like the organisation's own. Whatever the colour, texts stay readable (contrast of at least 4.5, WCAG 2.2): the server picks black or white for what is written on it, and makes it a little darker or lighter where it is a text itself. A white logo gets something dark behind it. Invoices keep the look that they were issued with.
- **Public map:** drivers find the sites where they can pay by card, without an account: what is free right now, which plugs there are and how fast they are, and what it costs. They can look for a plug or a power, or for what is near them.
- **Compared with Stripe:** once an hour the server reads what Stripe itself has booked and compares it with the ledger, payment by payment. A refund that failed later or a payment that was disputed shows up as a difference ([how that works](docs/costs.md#does-stripe-say-the-same)).
- **App for technicians**, for Android and iOS: their tickets with checklists, photos and spare parts, also without a signal. They scan a station's code to see what is open there. What they answer, note or finish is saved on the phone and sent once there is a connection, in order and never twice. If the server refuses something, the ticket says why, and the technician decides ([how it works](technician/README.md)).
- **App for drivers**, for Android and iOS: the public map with its filters, and each site with its prices and free charging points. Drivers scan the code, pay with Stripe in the phone's browser, follow the car while it charges, stop it and get the receipt and the invoice. It needs no account, asks for the position only when you want to see what is near you, and finds the car again after it was closed or without a signal ([how to run it](app/README.md)). With a Firebase project of your own, the phone also says when the car is full.
- **Invoices:** each payment has its invoice as a PDF, for download or by email, with numbers that have no gaps. If something is given back, the invoice is cancelled and replaced, never changed ([how that works](docs/costs.md#invoices)).
- **Shares for site owners:** a hotel or a landlord gets a part of the revenue, an amount for each kWh, or both. Once a month is over, the statement is written, booked and ready as a PDF ([how that works](docs/costs.md#shares-of-site-owners)).
- **Roaming partners:** connect with other networks over [OCPI](https://github.com/ocpi/ocpi) 2.3.0 or 2.2.1, the open protocol by the EVRoaming Foundation. An owner invites a partner or takes up an invitation, the servers exchange their keys, and either side can end it at any time. Partners can then fetch the sites you share, with the state of each charging point and the prices without tax, and are told within seconds when something changes. One that couldn't be reached hears later what is so by then. Their drivers charge there with the card of their network, or start and stop from its app. If the partner wants to be asked first, it is asked while the driver waits. It follows the session and gets the bill once it is over. The cards that you allow can charge at partners' stations, too: you see where those are and what they cost, can start and stop there from the website, and follow each session. Every bill that a partner sends is worked out again from its own prices, and whatever doesn't add up is shown, such as a session that is billed twice. Tried [between two servers](interop/README.md#roaming-between-two-servers) of Chargeweave, and in 2.2.1 with [an OCPI library written by others](interop/README.md#roaming-with-the-ocpi-of-others), not yet with a network in operation.
- **Waiting for cheap electricity:** say how long cars usually stay at a site and what they need, or when one car leaves, and they charge when electricity costs least, all together within what the circuits allow. An optimiser ([HiGHS](https://highs.dev)) plans every site again every five minutes, and load management still decides what is safe ([how a plan is made](docs/planning.md)). A new car charges for a few minutes first, to show what it takes. If the planner or the prices are gone, cars charge at once. In four simulated weeks with real prices, a kWh cost 26.6 % less at the exchange than when all charge at once ([how that was measured, and what it doesn't show](bench/README.md)).
- **Solar power:** cars use what a roof gives beyond what the building takes, if that costs less than the grid. It needs no meter of its own: the building's goes below zero, and what it said at the same time of the last seven days is what the planner expects. No circuit ever counts on it.
- **Cars that give power back:** while electricity is dear, vehicles of your own fleet can help to supply the site, and charge again before they leave. It is off until you say for a vehicle how full its battery has to stay. Nothing goes to the grid on purpose, the fuses count what flows back too, and a station that loses its connection stops ([what it takes](docs/planning.md#cars-that-give-something-back)). It needs OCPP 2.1 and has only been tried with simulated stations and cars.
- **Plug and Charge** (ISO 15118-2) for an organisation's own stations and cars, as in a depot: the driver plugs in, and the car pays with a contract of its own. The organisation gets a root of its own. Each station with OCPP 2.0.1 or 2.1 is given the root and has a certificate signed for a key that never leaves it, good for 90 days and renewed 30 days before it ends. A contract is a card that a car holds, good for two years: its certificate and key are downloaded once and put into the car, and it can be blocked, renewed or given to a vehicle like any other card. The gateway checks the car's certificate on each charge, or its fingerprints if the station sends only those. It has been tried with EVerest's simulated car and station, not with real ones. Roots of public networks, certificates for ISO 15118-20 and contracts that a car fetches through the station aren't supported.
- **Battery at the site:** it fills up when electricity is cheap or the roof gives too much, and helps out when electricity is dear. Its controller [reports with a key of its own](docs/battery.md) and hears what to do for the next minute. Cars come first: the battery gets what is free for sure, and what it gives never counts as room.
- **Why this power?** Each session says what its car may take right now and what keeps it from getting more, and what it was before: the station, the car itself, a full circuit and how many cars share it, other cars that charge first, or cheap electricity that is enough for what it needs.
- **What if?** Goes through one of the last eight days at a site again with the cars that came then: what it cost, what it would have cost if all had charged at once, and what a plan would have saved, also with a bigger or smaller grid connection or with a battery.
- **Message inspector:** owners and operators look up what a station and the gateway said to each other in the last 30 days, each message with its answer, for a whole station or one charging session.
- **Search from anywhere:** Ctrl K (⌘ K on a Mac) finds stations, sites, tickets, vehicles, cards and pages by any words from their name, address or number, and opens them without the mouse.
- **The website** for all of this, in English and German, light and dark. It keeps the session in a cookie that scripts can't read and calls the API only from its own server.
- **A database login with few rights:** the server can read and write rows but can't change tables, and it refuses to start with a login that row-level security doesn't apply to. Migrations run separately, as the owner.

## Screenshots

[**Watch the video**](https://abdullahrather.github.io/chargeweave/#video): two minutes, recorded from the real pages while a simulated city runs.

![Hanover in dark colours with 5,000 simulated charging stations: rings on the map show how many are free, charging or not connected, beside a list of the sites](docs/screenshots/11-city.webp)

A simulated city of 5,000 stations, while it runs.

| Stations | A station |
|---|---|
| ![Two sites with their stations: how many charging points are free, charging or out of order](docs/screenshots/2-stations.webp) | ![A station in dark colours: one car charging at 62 percent, a free charging point, and buttons to start, stop and unlock](docs/screenshots/3-station.webp) |
| **A charging session** | **What the station said about it** |
| ![A finished fast charge in dark colours: 80 kWh in 51 minutes, with curves for power, energy and battery level](docs/screenshots/5-session.webp) | ![The OCPP messages about this session, one of them opened together with its answer](docs/screenshots/6-messages.webp) |
| **The map** | **Alarms** |
| ![Sites on a map of Kiel, each with a ring that shows what its charging points do, and a list beside it](docs/screenshots/7-map.webp) | ![Four alarms: a station unused for days, a faulty one, one without connection, and a whole site without connection that somebody takes care of](docs/screenshots/8-alarms.webp) |
| **One command for many stations** | **Search with Ctrl K** |
| ![23 stations are taken out of service: 16 agreed, 2 wait until the car has finished, 2 refused, 2 are not connected](docs/screenshots/9-bulk.webp) | ![The search in dark colours: two sites in Kiel](docs/screenshots/10-search.webp) |
| **Ten vans share a fuse** | **Cars get what the building leaves** |
| ![The circuit of a van depot: ten vans with 11 or 12 A each fill all three phases to exactly 112 of 112 A](docs/screenshots/12-circuit.webp) | ![The circuit of an office park in dark colours: what the building takes right now, and what each car takes of what it may](docs/screenshots/13-building.webp) |
| **Why a car gets this power** | **What a past day would have cost** |
| ![A charging session in dark colours: the car may take up to 3.5 kW, because the main circuit is full and two cars share it](docs/screenshots/15-why.webp) | ![A day with seven cars: 39.57 euros as it was, 38.36 with all at once, 35.27 planned, with a grid connection of 32 amps](docs/screenshots/16-what-if.webp) |
| **Which vans will be ready** | **The depot as it really is** |
| ![Departures of a depot in dark colours: each van with its battery level, when it leaves, and when it will have enough](docs/screenshots/17-departures.webp) | ![The plan of a depot: two rows of stations with a lane between them, each with its van and battery level](docs/screenshots/18-site-plan.webp) |
| **What electricity costs today** | **What a driver pays, line by line** |
| ![Exchange prices of a day as bars: almost nothing until seven in the morning, up to 15 cents in the evening](docs/screenshots/14-prices.webp) | ![The cost of a charging session: 26 kWh at the night price and 27.5 kWh at the day price, with the times and the tax](docs/screenshots/19-cost.webp) |
| **A guest pays at the station** | **What guests paid, compared with Stripe** |
| ![Three phones: the prices at a charging point, the running session with its amount in dark colours, and the receipt](docs/screenshots/20-guest.webp) | ![Card payments: Stripe's own list and the ledger agree, and below it each payment with its invoice](docs/screenshots/21-payments.webp) |
| **The app for drivers** | **The public map** |
| ![Three phones: the map with free charging points, the car while it charges with energy and amount, and the receipt in German and in dark colours](docs/screenshots/22-app.webp) | ![Sites around Hanover where drivers can pay by card: rings show what is free, beside a list with plugs and power](docs/screenshots/23-public-map.webp) |
| **Uptime of a station** | **The app for technicians** |
| ![A month of a station: two strips show when each charging point was offline, faulty or out of service, with 98.94 and 89.27 percent, above the list of what was reported](docs/screenshots/24-uptime.webp) | ![Three phones: a checklist, six changes that wait for a connection, and the finished ticket in German and in dark colours](docs/screenshots/25-technician.webp) |
| **Analytics** | **A question in your own words** |
| ![Thirty days of a network: 121,413 kWh in 5,515 charging sessions, revenue, 99.48 percent uptime, and bars for each day](docs/screenshots/27-analytics.webp) | ![The assistant names the three sites with the most energy in seven days, and says that it looked at the analytics](docs/screenshots/28-assistant.webp) |
| **Why is this station faulty?** | **What a site needs if more cars come** |
| ![A report in dark colours about a station that became too hot: what it rests on, each point with the messages that show it, and what isn't known](docs/screenshots/29-why-faulty.webp) | ![Half as many cars again in dark colours: seven charging points and a fuse of 100 A are enough](docs/screenshots/30-growth.webp) |
| **Plug and Charge** | |
| ![Stations in dark colours, each ready with a certificate until March 2027](docs/screenshots/31-plug-and-charge.webp) | |
| **The start page** | **On a phone, in German** |
| ![The start page: what Chargeweave is for, beside a weave of cables with one lit up](docs/screenshots/1-start.webp) | ![The same station in German on a phone](docs/screenshots/4-phone.webp) |

The people, companies and addresses are made up.

## Run it locally

You need Docker, and Node.js 24 for the website. No paid service is needed.

```sh
docker compose up -d
curl localhost:8400/healthz   # {"database":"ok"}

cd web
npm ci
npm run dev                   # http://localhost:3000, in English and German
```

The API is described at http://localhost:3000/en/developers, and can be tried out at http://localhost:8400/docs. Emails don't leave your computer: read them at http://localhost:8027, for example to open the link that confirms a new account.

No charger at hand? The [simulator](simulator/README.md) is one, and brings the cars too. It can also fill an organisation with [a whole city](simulator/README.md#a-whole-city) of them.

A charging station connects to `ws://localhost:8401/ocpp/<organisation id>/<identity>` and signs in with its identity and password (Basic authentication, OCPP security profile 1). [HAProxy](server/haproxy.cfg) shares the stations out between two gateways. Outside your own computer, it or another proxy in front of it has to speak TLS.

## Run it on your own server

[`deploy/`](deploy/README.md) starts everything with ready-made images on one server, with TLS certificates that renew themselves. It can [back itself up](deploy/README.md#back-it-up) all the time and go back to any moment of the last two weeks. If you like, it also [watches itself](deploy/README.md#watch-it): a dashboard shows how the stations, load management, the API and the database are doing, and an email says when something is wrong. There is also [a Helm chart](deploy/helm/README.md) for Kubernetes.

## Personal data

People can download what is stored about them and delete their account, and owners can do the same with a whole organisation. [What is kept for how long](docs/personal-data.md) is in one place.

## Security

[How it is protected](docs/security.md) says what stops whom, what isn't protected, and how it is checked. Report holes as in [SECURITY.md](SECURITY.md).

## What's where

| Folder | What |
|---|---|
| `brand/` | the logo; `npm run brand` in `web/` draws the icons of the website and the apps, the picture for shared links and the logo in emails from it |
| `api/` | the API contract (OpenAPI 3.1), generated from the server's code |
| `server/` | the API server, the gateway for charging stations, load management and the planner, each a process of its own, in Python with FastAPI and PostgreSQL |
| `web/` | the website, in Next.js and TypeScript |
| `app/` | [the app for drivers](app/README.md), for Android and iOS, in Expo and TypeScript |
| `technician/` | [the app for technicians](technician/README.md), for Android and iOS, also in Expo and TypeScript |
| `deploy/` | [everything on one server of your own](deploy/README.md), with TLS, or [on Kubernetes](deploy/helm/README.md) |
| `sdk/` | [the API from TypeScript and JavaScript](sdk/README.md), with a check for the signatures of webhooks |
| `simulator/` | charging stations and cars to try it with, in Python |
| `interop/` | charging sessions with charger software written by others, the SDK with a real server, and roaming between two servers and with an OCPI library by others |
| `site/` | the [documentation](https://abdullahrather.github.io/chargeweave/), made from the Markdown files here: `npm ci && npm run dev` |
| `bench/` | [what the optimiser saves](bench/README.md), compared with simpler rules on real prices |

## Settings

The server reads its settings from the environment.

| Variable | Meaning | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string, for the role `chargeweave_app` | required |
| `WEB_URL` | where the website runs, for links in emails and the way back after paying | `http://localhost:3000` |
| `SMTP_HOST`, `SMTP_PORT` | the mail server | `localhost`, `1025` |
| `SMTP_FROM` | the sender of emails | `Chargeweave <no-reply@chargeweave.example>` |
| `STRIPE_KEY`, `STRIPE_WEBHOOK_SECRET` | the Stripe account that guests pay to | none, so no payments |
| `FIREBASE_CREDENTIALS` | the key file of a Firebase service account, for [messages to drivers' phones](app/README.md#messages-when-the-car-is-full) | none, so no messages |
| `STRIPE_URL` | where Stripe answers, or the stand-in for it | `https://api.stripe.com` |
| `SECRETS_KEY` (`ROAMING_KEY` until v0.13, which still works) | encrypts the tokens of roaming partners and the secrets of webhooks, single sign-on and Plug and Charge, the same for the API and the gateway; make one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` | none, so no roaming, webhooks, single sign-on or Plug and Charge |
| `ANTHROPIC_API_KEY` | lets [Claude](https://platform.claude.com) answer questions about the network; paid for by the owner of the key | none, so no questions |
| `AI_URL`, `AI_KEY` | instead of Claude, any model behind the interface of OpenAI, such as `http://localhost:11434/v1` for [Ollama](https://ollama.com) | none |
| `AI_MODEL` | which model; needed with `AI_URL` | `claude-opus-5-6` |
| `AI_QUESTIONS_A_DAY` | how many questions each organisation may ask within a day | `200` |
| `ROAMING_URL` | where partners reach the server's `/ocpi` | `http://localhost:8400/ocpi` |
| `ROAMING_PRIVATE_PARTNERS` | `true` lets partners be on this machine or network and without TLS, only for trying it out | `false` |
| `SCIM_URL` | where identity providers reach the server's `/scim/v2` | `http://localhost:8400/scim/v2` |
| `SSO_PRIVATE_PROVIDERS` | `true` lets organisations sign in with an identity provider on this machine or network and without TLS; every owner of an organisation can then make the server ask there | `false` |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | sign-in for the mail server; with them, the connection has to be encrypted | none |
| `OTEL_EXPORTER_OTLP_ENDPOINT` and [the others of OpenTelemetry](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) | where measures and traces go, over HTTP | none, so nothing is measured |
| `FORWARDED_ALLOW_IPS` | proxies whose `X-Forwarded-For` is trusted; rate limits need the visitor's real address | `127.0.0.1` |

The website reads `API_URL`, where it reaches the API (default `http://localhost:8400`), and `GATEWAY_URL`, the address it tells people to enter in their chargers (default `ws://localhost:8401`). Set `WEB_URL` when building it too, so shared links show their picture and the codes on the stations lead to it; the image in `deploy/` takes it when it starts. The background of the map comes from [OpenFreeMap](https://openfreemap.org), which needs no key; to use a server of your own with the same files, set `NEXT_PUBLIC_MAP_URL` when building. Run it behind a proxy that sets `X-Forwarded-For`: without one, visitors can make the header up and get around the rate limits.

`python -m chargeweave.migrate` creates and updates the tables; Docker Compose runs it before the server starts. It also needs `MIGRATION_DATABASE_URL`, for the owner of the database, and creates the role `chargeweave_app` if it is missing.

## Checks

```sh
docker compose up -d postgres   # the server's tests use it
(cd server && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest)
(cd simulator && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest)
(cd bench && uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest)
(cd app && npm run lint && npm run typecheck && npm test)
(cd technician && npm run lint && npm run typecheck && npm test)
(cd sdk && npm run typecheck && npm test)
cd web && npm run lint && npm run typecheck && npm test && npm run build
```

The browser checks go through the website as two people would, and look at every page for accessibility problems and for content wider than the screen. They need the Docker Compose set-up and the website running (`npm run build && npm start`):

```sh
docker compose -f compose.yaml -f web/e2e/compose.yaml up -d --build   # with an AI model that only pretends
cd web && npx playwright install chromium && npm run test:e2e
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security problems go through [SECURITY.md](SECURITY.md).

## Licence

[AGPL-3.0](LICENSE). You may use, study, change and share it. If you run a changed version for others over a network, you must offer them its source code. The simulator and the SDK have a licence of their own, [Apache-2.0](simulator/LICENSE).
