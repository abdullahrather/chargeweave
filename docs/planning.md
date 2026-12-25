# How cars wait for cheap electricity

Two parts decide what a car gets. The **planner** works out when it should charge, so that electricity costs little and everybody leaves with enough. **Load management** has the last word: it shares what the circuits carry and tells the stations. A wrong plan can cost money, but it can't overload a fuse.

## What it needs to know

- **Prices** for every quarter of an hour, from the German day-ahead market. Until tomorrow's are published in the early afternoon, the planner expects the mean at the same time of the last seven days.
- **How long a car stays and what it needs.** What someone says about one car on the page of its charging session counts first, then the timetable of the vehicle its card belongs to, then what is usual at the site, which you enter on the page with its circuits. Without any of them, cars charge at once.
- **Timetables** say when a vehicle leaves on each day of the week and on days that are different, by the clock in Germany. They ask for a number of kWh, or for how full the battery has to be. A percentage is worked out from the battery's size and the level the station reports, plus 15 % for what gets lost on the way into the battery. Many stations don't report the level, above all with AC. Then the battery counts as empty: the vehicle leaves with enough, but may charge more, and in dearer hours, than it needed to. A vehicle that is still there two hours after its time is planned for its next departure.
- **What the car takes.** A new one charges for three minutes first, to show how much and on how many phases.
- **What the building takes,** if [its meter](building-meter.md) reports it. Later it is expected to take the mean at the same time of the last seven days. Where nobody measures, it counts with half of its maximum.

## How a plan is made

Every five minutes, and when something changes, each site is planned anew for all of its cars together, in quarters of an hour until the last one leaves. The solver is [HiGHS](https://highs.dev). A plan

- keeps every phase of every circuit within its limit,
- gives each car what it needs, 45 minutes before it wants to leave, because drivers also leave early. If that doesn't fit, it comes as close as it can, whatever the price,
- and then costs as little as possible: the exchange price and what the site pays on top, or what solar power would have earned if it had been sold.

A car that is charging is only stopped if that saves at least a cent, and at the same price sooner is better.

Only the part of the plan for right now is used. By the next one the cars that have come since are known too.

## Who comes first

Cars at a full circuit get equal shares. But if a plan leaves a car more than 1 kWh short, that car comes before the others: it gets as much as it can take, and they share the rest. As long as there is room, each of them still gets the 6 A that a car needs to charge at all. If there isn't, they wait and take turns.

- It stays first until those 6 A would be enough for it. If it lost its place as soon as things look better, cars would swap places every few minutes.
- This needs a departure that somebody entered, for the vehicle or for this session. What is usual at a site is a guess, and doesn't put anyone first.
- If several cars are short, they share equally among themselves.
- The circuits are as safe as before. Who comes first only changes who gets the power, never how much there is.

A car that hasn't charged yet can't come first, because nobody knows what it takes. And vehicles that are still on the road aren't planned for, even if their timetable is known. That only matters where the connection is just big enough: in [four simulated weeks](../bench/README.md#vans-that-have-to-be-ready) every van was ready down to a connection of 15 % of what all charging points could take at once, but not at 12 %, where all could have been.

## Cars that give something back

A vehicle of your own fleet can help to supply the site while electricity is dear, and charge again before it leaves. It is off until you enter on the vehicle's page how full its battery has to stay, between 10 and 90 %. Then the planner treats it like a battery that leaves: what it gives has to save more than the losses both ways and 4 cents of wear for each kWh. It never gives so much that less than that is left, and it is never charged fuller than it needs, only to give that away. Once it has what it needs, it stays there instead of charging on to 100 %.

It takes a lot to work:

- a station and a car that can do it, over OCPP 2.1 and ISO 15118-20. They say how much they can give, at least 6 A,
- a station that reports how full the battery is, and the size of the battery on the vehicle's page,
- a time to leave that somebody entered, for the vehicle or for this session,
- a session that began with the vehicle's card held to the station while the station was connected. Only then can the server allow it. One that was started from the website can't give anything back, and neither can one for which the station didn't ask,
- a few minutes of charging first, to show how many phases the car uses.

Load management has the last word here too, and looks every half a minute, or as soon as something changes:

- Together the cars give at most what the site takes at that moment, less 500 W: what the building's meter says, and the other cars. So nothing should flow into the grid, apart from the moments until it notices that something was switched off. Where the building has no meter, only the other cars count.
- What flows back loads the cables too. On no phase of a circuit do they give more than its limit, whoever takes something there at the same time.
- What they give never counts as room for other cars.
- Less comes before more: until a station has confirmed that its car gives less, no other car gives more.
- Each order runs out after ten minutes, and a station that loses its connection has to stop after one.

Nothing is paid for what a car gives back. It has been tried with this project's own [simulator](../simulator/README.md), not yet with a real station or car.

## When something is missing

A plan counts for eleven minutes. If the planner, the prices or the server are gone, cars charge as if there had never been a plan, and load management goes on without it. A car that has got what it needs isn't held back any more, and one that stays longer than expected goes on charging.

## Looking back

- The page of a charging session says why its car gets this power, now and before.
- **What if?**, linked from the page with the site's circuits, goes through one of the last eight days again: as it was, with all cars charging at once, and planned. Try another grid connection or a battery.

What it saves, compared with simpler rules on real prices, is in [Is the optimiser worth it?](../bench/README.md)
