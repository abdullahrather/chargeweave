# A battery at the site

A battery fills up when electricity is cheap or the roof gives too much, and helps out when electricity is dear. On the page with the site's circuits, enter how much it holds and its power at the circuit it hangs on, and make a key for its controller.

The controller reports every ten seconds, and hears in the answer what to do:

```sh
curl https://<your API server>/organisations/<organisation>/circuits/<circuit>/battery/reports \
  -H 'Authorization: Bearer <key>' \
  -H 'Content-Type: application/json' \
  -d '{"percent": 62.5, "watts": -4200}'
# {"watts":-8000,"seconds":60}
```

- `percent` is how full the battery is. `watts` is what it takes right now, below 0 when it gives power.
- The answer says the most that it may take from now on, or give if it is below 0. After `seconds` without a new answer the battery **has to stop**.
- When it gives more than the site uses, the controller should give less, so that nothing is fed into the grid.
- The building's meter must not count the battery.
- The key only works for this. It is shown once, and a new one replaces it.

## What Chargeweave makes of it

- **Cars come first.** The battery only takes what is free for sure on every circuit above it, even if each station did the worst it could.
- **What it gives never counts as room for cars,** because it may be empty or fail at any moment.
- It is planned [together with the cars](planning.md). About 5 % is lost when it is charged and again when it gives power, and each kWh it gives counts 4 ct for its wear. So it stays idle when prices differ too little.
- After five minutes without a report it isn't planned any more.

This was tested with simulated batteries, not yet with a real one.
