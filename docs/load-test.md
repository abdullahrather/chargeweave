# How many stations one gateway holds

One gateway process held 5,000 simulated stations on a laptop, and answered half of their messages within 12 to 25 ms. This page says how that was measured and what it doesn't show.

## Result (23 December 2026)

5,000 stations came at 100 a second, more than the gateway takes. It let in as many as it could and asked the others to come back. All were connected after 122 seconds. The slowest answer in that time took 3.8 seconds.

After that, for three minutes, with every station sending a heartbeat each 30 seconds (ten times as often as the gateway asks for) and 1,000 of them charging and sending a reading each minute:

| Message | Count | Half within | 95 % within | 99 % within | Slowest |
|---|---|---|---|---|---|
| Heartbeat | 27,019 | 12 ms | 26 ms | 43 ms | 611 ms |
| Meter reading, OCPP 1.6 | 1,500 | 24 ms | 57 ms | 99 ms | 128 ms |
| Meter reading, OCPP 2.0.1 | 1,500 | 25 ms | 64 ms | 104 ms | 128 ms |

- No station lost its connection.
- The gateway used at most 348 MB of memory. It kept one CPU core busy while the stations connected, and a fifth to all of one afterwards.
- Every message but the heartbeats was saved in PostgreSQL before it was answered.

## What it doesn't show

- **The simulator, the gateway and the database shared one laptop** (Intel Core Ultra 9 275HX, 24 cores, 31 GB), so there was no network in between. The simulator was itself up to 540 ms late at its worst moment, which is part of the slowest times.
- **The stations are simulated.** Real ones are slower to connect again, and lose their connection on bad mobile networks.
- **It ran for minutes, not days.**
- **The limit wasn't looked for.** Several gateways side by side aren't supported yet.

## Do it yourself

Start everything as in [Run it locally](../README.md#run-it-locally), create an account and an organisation, then:

```sh
cd simulator
export CHARGEWEAVE_EMAIL=… CHARGEWEAVE_PASSWORD=…
uv run chargeweave-simulator load <organisation id> --stations 5000 --heartbeat 30 --seconds 180
```

For the numbers above, the gateway ran outside Docker (`uv run python -m chargeweave.gateway` in `server/`).
