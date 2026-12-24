# What a charging session costs

## Which prices count

Those of the station's price list, else those of its site's list, else those of the usual one. The version that counted when the session **began** stays until its end, so a driver pays what was on display then. That is also so if the station reports the session hours later.

Prices for certain times still change during a session: a list with a night price from 22:00 has both prices in it. The clock in Germany counts, and prices change only at full quarters of an hour.

## From readings to amounts

1. The meter readings cut the session into pieces. Between two readings, energy counts as evenly spread. That matters only if the price changes in between.
2. A piece counts as **charging** if the car took 100 W or more on average, and as **standing** otherwise. Less than five minutes without charging count as charging if the car charges after it.
3. While load management lets the car have nothing, the time counts as neither. Nobody pays for waiting that isn't their fault.
4. Of several prices of a kind, the first that fits counts. Free minutes are used up by the first minutes of standing.
5. Each line is rounded once, half up, to the hundredth. The total is the sum of the lines. Prices contain the tax, and the tax is worked out from the total.

An example: 40 kWh from 21:00 to 23:00 with 0.49 € and 0.39 € from 22:00 on. 20 kWh × 0.49 € = 9.80 €, and 20 kWh × 0.39 € = 7.80 €. Together 17.60 €, of which 2.81 € are tax at 19 %.

## When more is reported

Stations report late when they had no connection. The cost is then worked out again with all readings. The new result comes beside the old one, and the newest counts.

In the ledger the first booking is taken back by its opposite, and the new amount is booked. Nothing is changed or deleted, and a month that is over stays as it is: a correction belongs to the month in which it was made.

## The ledger

| Account | A session of 17.60 € | Taking it back |
|---|---|---|
| `drivers`: what they owe | +17.60 € | −17.60 € |
| `revenue`: without tax | −14.79 € | +14.79 € |
| `tax` | −2.81 € | +2.81 € |

Every booking adds up to zero. PostgreSQL checks that itself at the end of each transaction. It also refuses changes, entries added later, and a second booking of the same result. The server's login can only read and add.

Each month can be downloaded as CSV: one line for each booking, or for accounting programs one line for each account with debit and credit. Those add up to the same sum. The numbers that your accounts have there are assigned in that program.

## Payments by card

A guest lets an amount be reserved on a card, through [Stripe](https://stripe.com). When the session is over, what it costs is taken and the rest is let go.

- Never more than was reserved is taken. If the session costs more, the rest stays on `drivers`.
- If a later report makes it cheaper, the difference is given back. If it makes it dearer, nobody is charged again.
- Below the least amount that Stripe charges (0.50 €), nothing is taken.
- What should happen is written down first and then done. The server asks until it gets an answer, and looks at what Stripe has already done before it does anything again. So each amount is taken and given back once, whatever crashes in between.
- What Stripe tells the server by itself is only a reason to ask Stripe. It does no harm if it comes twice, late or never.
- The card number is typed on Stripe's page. It never reaches this server.

| Account | 17.60 € paid, 0.51 € fee | 2.00 € given back |
|---|---|---|
| `drivers` | −17.60 € | +2.00 € |
| `provider`: what lies with Stripe | +17.09 € | −2.00 € |
| `fees` | +0.51 € | |

On your computer a small stand-in answers in place of Stripe, with a page at http://localhost:8402. No money moves there. With a Stripe account, set `STRIPE_KEY`, `STRIPE_WEBHOOK_SECRET` and `STRIPE_URL` and let Stripe send its events to `/payments/stripe-events`.

### Does Stripe say the same?

The ledger knows what the server had Stripe do. Stripe keeps books of its own, and they may say something else: a refund fails days later, a driver has the bank take a payment back, or someone gives money back on Stripe's website.

So once an hour the server reads what Stripe has booked and compares it with the ledger, payment by payment. The page **Card payments** says whether both agree, and lists every payment for which they don't, with both amounts. What was booked in the last few minutes, or is still under way, waits for the next hour. If Stripe has booked something for a payment that the server doesn't know, that is in the server's log as an error.

## Guests at the charging point

Someone without an account scans the code on the station, sees the price and pays by card. An operator allows this for each site and sets how much is reserved (20 € to 5,000 €). The station's page then has the codes to print, one for each connector. The site also appears on the public map, with its name, address, prices and what is free. Stations don't say themselves which plug they have and how much power they give, so operators enter that on the station's page.

- Once the amount is reserved, the station is told to start. If no car is plugged in within 10 minutes, the whole amount is let go.
- The guest's page shows the energy and the amount so far, and has a button to stop.
- Charging is stopped shortly before the cost reaches what was reserved. How close it gets depends on how often the station reports.
- The address of the guest's page is the only key to it. The server keeps a hash of it, not the address itself.
- Two guests can't pay for the same connector at once: the second one's amount is let go.

## Invoices

As soon as the money is taken, there is an invoice over exactly that amount. The guest downloads it as a PDF or has it sent by email, and the operator finds it next to the payment. Before guests can pay, an owner enters who the invoices are from.

- The numbers of an organisation have no gaps. An invoice is saved in the same database transaction that says the money was taken, and until then nobody else gets the next number.
- An invoice is never changed. If something is given back, a cancellation takes it back and a new invoice has the right amount.
- What a session cost beyond the reservation is on the invoice as "not charged".
- It keeps the names, addresses and prices as they were on that day.
- A company's name and address can be entered before paying, not afterwards.
- The email address is used for that one email and not stored.
- The files meet PDF/A-2a, made for keeping, and PDF/UA-1, for screen readers. If a name has letters that the font doesn't have, the file is made without these standards.

## Shares of site owners

Stations often stand on someone else's ground, such as the car park of a hotel. For each site an owner of the organisation can enter what that someone gets: a part of the revenue without tax, an amount for each kWh, or both. The page of the site shows how much it is so far this month.

- About an hour after a month is over, the server writes the statement and books what is owed: `shares` against `owners`.
- A month is what was booked in it. Bookings never move to another month, so whatever a station reports late is in the next statement, and that one can be below zero.
- What is agreed when the month ends counts for all of it.
- A statement is never changed. It keeps names, addresses and shares as they were, and can be downloaded as a PDF.
- If the server was off when a month ended, the statement is written when it is back.

| Account | Session: 5.35 € for 10 kWh | Month: 40 % and 0.02 € for a kWh |
|---|---|---|
| `drivers` | +5.35 € | |
| `revenue` | −4.50 € | |
| `tax` | −0.85 € | |
| `shares` | | +2.00 € |
| `owners` | | −2.00 € |

## Is it right?

The [simulator](../simulator/README.md) works out a bill of its own for every session, from what its meters really counted and with code of its own. Then it compares every line with the server's, and the total with the ledger.

On 24 December 2026 it did that for two runs of the city with 100 stations, lost signals, repeated messages and connections that were cut: 91 sessions in 45 minutes (993.36 €) and 69 sessions in 15 minutes (891.18 €). Every line was the same to the cent. In two sessions load management had let the car have nothing for a time. What those pay for standing there was not compared, because only the server knows how long that was.

On the same day it did it twice more, now with drivers who have no card and pay as guests: 30 minutes with 76 sessions, 7 of them paid by guests (79.99 €), and 25 minutes with 71 sessions, 8 of them paid by guests (72.08 €). Each guest paid exactly what the session cost. In each run one more guest drove on without charging. After the first of these runs the simulator's comparison itself had to be corrected, because it didn't know yet how guests are booked and shown. The second one ran after that and found no difference.

For all these runs the price lists were dated back in the database, so that cars that had already been there for hours had a price too.

## Limits

- When a station itself pauses a car, and not load management, that counts as standing.
- Sessions that began before the first price list cost nothing.
- A price list has one currency. Invoices are PDF files without the data of an e-invoice (ZUGFeRD or XRechnung). In Germany, invoices up to 250 € don't need that.
- Payments have been tried with the stand-in only, not with Stripe itself.
- Money that Stripe pays out to your bank account isn't booked. So `provider` is what Stripe has ever kept for you, less its fees.
- Differences between Stripe and the ledger are shown, not put right.
- Sessions that cost nothing aren't booked, so they aren't in a statement, not even their kilowatt-hours.
- The shares are worked out before the fees of the payment provider.
- Money for the owners of sites is transferred outside of Chargeweave, and it isn't recorded that this was done.
