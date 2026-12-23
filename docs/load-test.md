# How many stations it holds

A simulated city of 5,000 charging stations ran for half an hour on a laptop. 1,000 stations lost their connection at once, and one of the two gateways was killed. Afterwards the server knew every session, every reading and every kilowatt-hour as the stations did.

One gateway process alone held as many stations, and answered half of their messages within 18 to 27 ms. The website stayed quick with all of them.

With load management at 1,650 sites, no fuse got too much while everything was connected, except at six sites in the first seven minutes, when all 5,000 stations connected at once. This page says how all of that was measured and what it doesn't show.

## Fuses with 5,000 stations (version 0.6.0, 23 December 2026)

The same city as below, but now every site has a limit for what it takes from the grid, well below what its cars could use at once. At homes, offices and shops the building takes power too, switches something on or off every three minutes, and has a meter that reports every ten seconds. Every second, the simulator adds up what the cars and the building really take on each phase.

It ran for 25 minutes. 1,000 stations had no signal for four minutes, another 1,000 were cut off for a minute, one of the two gateways was killed for a minute, and later the API server, which the meters report to.

| | |
|---|---|
| Sessions, readings and energy | 4,033, 141,703 and 74,825.807 kWh, all the same by the stations and by the server |
| Too much with everything connected | at 6 sites, for 32 to 46 seconds, up to 109.3 % of the limit |
| Too much while a station or the meter had no connection | at 23 sites, for 4½ minutes at most, up to 123.5 % |

When a building suddenly takes more, the cars have 30 seconds to make room before it counts as too much.

- **With everything connected,** it only happened in the first seven minutes. Both gateways used up their CPU core then, because 5,000 stations connected at once and each had to hear its limits, so some cars heard too late that they have to take less. All six sites have a building. After that it didn't happen again.
- **Without a connection,** nobody can tell the cars to take less when the building switches something on. Their limits run out by themselves after 10 to 12 minutes at the latest.
- The page that shows what each phase of a site carries was answered in 54 ms on average during an earlier run of the same kind.

**It took eight runs to get there,** one of them cut short, and this is why such a test is worth it:

| | Too much, with or without a connection |
|---|---|
| First run | up to 136.7 %. The API server was busy all the time, and saw too late what the buildings took |
| With load management as a process of its own | 553 times at 308 sites |
| Sites whose building takes more come first, and a reading is saved with one call to the database instead of eight | 93 times at 66 sites |
| Stations that had followed a new limit before their answer arrived were taken for disobedient, and all other cars at the site got less, then more again | fixed |
| The gateway sent limits that had been replaced in the meantime | fixed, and what lowers a car right now goes first |
| The run above | 41 times at up to 29 sites |

In the first runs all buildings also switched in the same second, which no real city does. That was changed after the second one. No finished run lost or changed a session, a reading or a kilowatt-hour.

## Nothing lost when things go wrong (version 0.5.0, 23 December 2026)

The [simulated city](../simulator/README.md#a-whole-city), 50 times its usual size: 5,000 stations at 1,650 sites, and two gateways behind a proxy, all in Docker. It ran for 30 minutes at real speed, as on a Friday at five in the afternoon.

| When | What | Until all were back |
|---|---|---|
| At the start | 5,000 stations connect, and bring reports of cars that were charging already | 2½ minutes |
| After 7 minutes | One part of the city has no signal for 4 minutes, as the scenario wants it: 1,000 stations | about 25 seconds after the signal is back |
| After 15 minutes | Another 1,000 stations, a fifth, are cut off for a minute | at most 25 seconds after that minute |
| After 19 minutes | One gateway is killed, and started again after two minutes. Its 1,952 stations connect to the other one | 2 minutes, all but five of them after 1 minute and 50 seconds |

In the end every station's own record was compared with what the API says:

| | By the stations | By the server |
|---|---|---|
| Sessions | 4,318 | the same |
| Meter readings | 92,992 | the same |
| Energy | 86,677.814 kWh | 86,677.814 kWh |

No session and no reading was missing, there twice or different. Along the way 3,251 sessions started while the station had no connection, 1,131 messages were sent twice because their answer got lost, 96 charging points broke down, and wrong clocks were set right 4,419 times.

- A gateway used at most 337 MB of memory, the database 834 MB.
- Both gateways used up their CPU core while the stations connected. That is what the 2½ minutes are.
- After the killed gateway was back, the stations stayed at the other one, and one gateway did the work of both. Nothing moves them back yet.
- An earlier run with the same result had shown a mistake: at the end, when all cars left at once, a busy gateway was taken for a dead one, and all its stations had to connect again. It is fixed, and this is the run after that.

## One gateway (version 0.4.0, 23 December 2026)

5,000 stations at 500 sites came at 100 a second, more than the gateway takes. It let in as many as it could and asked the others to come back. All were connected after 130 seconds. The slowest answer in that time took 6.6 seconds.

After that, for three minutes, with every station sending a heartbeat each 30 seconds (ten times as often as the gateway asks for) and 1,000 of them charging and sending a reading each minute:

| Message | Count | Half within | 95 % within | 99 % within | Slowest |
|---|---|---|---|---|---|
| Heartbeat | 26,967 | 18 ms | 73 ms | 112 ms | 578 ms |
| Meter reading, OCPP 1.6 | 1,500 | 26 ms | 227 ms | 282 ms | 329 ms |
| Meter reading, OCPP 2.0.1 | 1,500 | 27 ms | 227 ms | 277 ms | 341 ms |

- No station lost its connection.
- The gateway used at most 375 MB of memory. It kept one CPU core busy while the stations connected, and mostly a fifth to two fifths of one afterwards.
- Every message but the heartbeats was saved in PostgreSQL before it was answered.
- Meanwhile the server looked for alarms every 15 seconds, and one page with stations was read again every two seconds, as an open one is when something changes. Half of the time it was there within 0.11 seconds, and never took longer than 0.6.

## The website

The same number of stations, 5,000 at 500 sites with two charging points each, but only as rows in the database. Times are from asking for a page until its heading is on the screen, in Chromium on the same laptop:

| Page | Seen after | Sent, compressed |
|---|---|---|
| Stations, 100 at a time | 0.4 to 0.9 s | 28 KB |
| All sites on the map | 0.5 s | 55 KB |
| Choosing stations for a command, all 5,000 on one page | 1.8 s | 162 KB |
| A command to 4,999 stations, while it runs | 0.2 s | not measured |

- Until version 0.3.0 the page with the stations showed all of them. With this many it was 14 MB and took the server over a second each time.
- The search with Ctrl K answers within 0.05 seconds on the server. The website waits 0.12 seconds for more letters before it asks.
- Sites are kept whole, so a single site with thousands of stations would still make a large page.

## What it doesn't show

- **The simulator, the gateway and the database shared one laptop** (Intel Core Ultra 9 275HX, 24 cores, 31 GB), so there was no network in between. The simulator was itself up to 665 ms late while the stations connected and up to 465 ms afterwards, which is part of the slowest times.
- **The stations are simulated.** Real ones are slower to connect again, and lose their connection on bad mobile networks.
- **It ran for half an hour at most, not for days.**
- **The fuses are calculated.** The simulator adds up amps; nothing was measured on a real circuit. Simulated stations keep to their limits as they should.
- **The limit wasn't looked for.** Two gateways held 5,000 stations; how many more they or others beside them would hold isn't known.

## Compared with earlier versions

| | 95 % of the readings within |
|---|---|
| The first test, version 0.2.0 | 57 to 64 ms |
| Version 0.3.0: keeps every reading, puts late and repeated reports in their place, checks cards | 144 to 152 ms |
| Version 0.4.0: also tells open pages what changed and looks for alarms | 227 ms |

The slower answers got slower, while the usual one takes about as long as before. In the last test a page was open too, and the API server and the website ran on the same laptop, which was not so before; how much of it is due to that wasn't measured.

## Do it yourself

Start everything as in [Run it locally](../README.md#run-it-locally), create an account and an organisation, then:

```sh
cd simulator
export CHARGEWEAVE_EMAIL=… CHARGEWEAVE_PASSWORD=…
uv run chargeweave-simulator load <organisation id> --stations 5000 --heartbeat 30 --seconds 180
```

For the numbers of one gateway, it ran outside Docker (`uv run python -m chargeweave.gateway` in `server/`).

And the city, with a check at the end:

```sh
uv run chargeweave-simulator city <organisation id> --size 50 --seconds 1800 --cut 0.2 --check --at 2027-01-08T17:00
```

After 19 minutes: `docker kill chargeweave-gateway-1`, and two minutes later `docker start chargeweave-gateway-1`.

For the fuses it was `--seconds 1500 --meter 60`, the gateway was killed after 16½ minutes and `chargeweave-server-1` after 20½, each for a minute. Start with a new city: `--remove` deletes the old one.
