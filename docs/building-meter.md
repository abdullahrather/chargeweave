# The building's meter

A circuit often feeds more than charging stations: lights, lifts, a kitchen. On the page with the site's circuits, enter the most that all of this takes from each phase. The cars then get what is left of the circuit's limit.

That maximum is rarely reached, so a meter can report what the building really takes. Make a key for it on the same page and send a reading every 10 to 60 seconds:

```sh
curl https://<your API server>/organisations/<organisation>/circuits/<circuit>/measurements \
  -H 'Authorization: Bearer <key>' \
  -H 'Content-Type: application/json' \
  -d '{"amps": [31.5, 28, 12.2]}'
```

- `amps` is what L1, L2 and L3 carry right now, without the charging stations and without circuits further down. A meter that also counts the cars doesn't work here.
- Less than 0 means that the building feeds solar power back. It counts as 0, because the next cloud may take it away.
- The key only works for this. It is shown once, and a new one replaces it.

## What Chargeweave makes of it

- The building counts with the highest reading of the last two minutes, and 1 A more. When it takes more than that, the cars get less within seconds. When it takes less, they get more once the higher reading is two minutes old.
- After two minutes without a reading, the building counts with its maximum again.
- What stations fall back to when they hear nothing leaves room for the building's maximum.

If the building suddenly takes more at the moment when the server or the connection is gone, nobody can lower the cars. Their limits then run out by themselves after 10 to 12 minutes at the latest, and until then the circuit may carry more than its limit.
