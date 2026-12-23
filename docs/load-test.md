# How many stations it holds

One gateway process held 5,000 simulated stations of one organisation on a laptop, and answered half of their messages within 18 to 27 ms. The website stayed quick with all of them. This page says how that was measured and what it doesn't show.

## The gateway (version 0.4.0, 23 December 2026)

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
- **It ran for minutes, not days.**
- **The limit wasn't looked for**, and this was one gateway. Several can run side by side, but how many stations they hold together isn't measured yet.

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

For the numbers above, the gateway ran outside Docker (`uv run python -m chargeweave.gateway` in `server/`).
