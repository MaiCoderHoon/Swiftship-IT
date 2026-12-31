# SwiftShip: where the money is leaking

**For:** VP Operations
**Figures as of:** 15 December 2026, 12:00 UTC
**Live dashboard:** https://swiftship-it.vercel.app

## The short version

We compared your orders, carrier tracking and carrier invoices, and found 51 problems that need someone to look at them. They put $6,431.95 at risk.

The data in this build is made up and deliberately messy. It shows how the tool works. None of these figures describes your real business yet.

| Problem | Cases | At risk |
|---|---|---|
| Late against the delivery promise | 13 | $3,204.40 |
| Carrier overcharges | 15 | $2,199.55 |
| Records that don't match each other | 17 | $1,028.00 |
| Shipments with no update for over 48 hours | 6 | $0.00 |

The dashboard also shows $56,318.45 of value exposed. That is the value of the orders and invoices touched by a problem. It is not money you have lost.

Disputed and credited both show $0.00, because nothing in the data records them.

Before you quote the late-delivery figure to anyone: we had no penalty terms, so we assumed 10% of order value for Enterprise customers and 5% for Standard. Please send us the contract rates.

## Monthly savings opportunity

You could save about $2,200 a month. This comes from a scaled snapshot, so treat it as an estimate. Over 30 days, about $4,500 is at risk: about $2,200 in late-delivery penalties and $2,300 in billing problems.

The estimate assumes that:

- You can prevent half of it. We picked that figure for planning and haven't measured it.
- The 43 days of data (2 November to 15 December 2026) are typical.
- The penalty rates above are correct.

## What I would do first

**1. Cut the late-delivery penalties.** 13 of the 41 orders that were due missed their promise (31.7%). For Enterprise it was 6 of 22, and for Standard 7 of 19.

- Orders already delivered late: $1,951.07 across 9 orders.
- Orders past their promise and still not delivered: $1,253.33 across 4 orders. You can still act on these.

Start with these:

- **ORD-1046** (Enterprise, BAR). Due 14 December 04:00 UTC, not delivered, last marked as delayed. $565.25.
- **ORD-1022** (Enterprise, ZPH). Due 13 December 10:00 UTC, not delivered, last marked as delayed. $343.75.
- **ORD-1024** (Enterprise, FFX). Delivered 19 hours late. $399.80. There is also a $599.70 refund claim on this order (INV-5054, 14 December). The data doesn't say whether it was paid or rejected, so check that before offering any credit.
- **ORD-1003** (Standard, BAR). Delivered late. $396.43. Check its value before you act: a second copy of the order gives it as $99,999.00 instead of $7,928.50. We kept the first copy and set the other aside. If the second is right, the penalty is far larger.

**2. Stop paying bills you shouldn't.** $2,199.55 across 15 invoices.

- **Billed twice:** ORD-1051 ($297.46) and ORD-1036 ($273.88).
- **Above the agreed rate:** ORD-1040 was billed $510.65 against a rate of $364.75. The excess is $145.90.
- **Billed although cancelled:** ORD-1052 ($322.28) and ORD-1018 ($262.99).

Please confirm the two cancelled orders before anyone disputes them. ORD-1018 is marked cancelled, but tracking says it was delivered on 21 November. ORD-1052 is marked cancelled, but tracking shows it was picked up on 30 November, with no delivery recorded. If either order really did ship, the charge may be fair.

**3. Trace the invoices that have no order.** Five invoices, $1,028.00, name orders that don't exist in your order system: ORD-9200 ($249.00), ORD-9201 ($87.00), ORD-9202 ($251.00), ORD-9203 ($235.00) and ORD-9204 ($206.00). Hold payment until someone can say what they are for.

These five are part of the 17 mismatched records. The other 12 carry no money at risk: 8 orders that have tracking but no order record, and 4 where the order status and tracking contradict each other.

## The stalled shipments

Six shipments have had no update for more than 48 hours. They count as $0.00 at risk because the missing update carries no penalty or bill of its own. They carry $29,442.00 of order value, so ask the carriers for a status now.

## Your first four weeks

**Day 1**

- Chase the carriers on ORD-1046 and ORD-1022.
- Hold payment on the five invoices with no order.
- Confirm the value of ORD-1003 and the status of ORD-1018 and ORD-1052.
- Name the owners in the table below.

**Week 2**

- Send the penalty terms and your dispute limit, so the figures can be rebuilt on real rules.
- Work through the 15 overcharges and dispute the ones that hold up.
- Get a status on all six stalled shipments.

**Week 3**

- Connect one real carrier feed and your real order export. Add a login first.
- Correct the quarantined rows at the source and reload.

**Week 4**

- Review the targets below against real data.
- Decide whether to add the other carriers and a daily automatic load.

## 30-day targets

These targets are proposals. Change them to suit you.

| Measure | Today | Target at day 30 | Owner |
|---|---|---|---|
| Late against promise, orders due in the period | 31.7% | Under 20% | Operations manager |
| Flagged invoices with a decision within 5 working days | Not tracked | 100% | Finance lead |
| Invoices with no order still untraced | 5 | 0 | Finance lead |
| Stalled shipments with no carrier answer after 1 working day | 6 stalled, answers not tracked | 0 | Carrier manager |
| Quarantined rows older than 5 working days | Not tracked | 0 | Data owner |

The dashboard can't filter by date yet, so the 30-day late rate has to be worked out separately.

## If a carrier feed goes down

**Signs:** a load adds no new tracking events, or the newest event is much older than usual. Shipments may then look stalled or late when they are not.

1. Ask the carrier when the feed stopped and when it will resend.
2. Until then, don't send apologies, disputes or penalty credits based on tracking from that carrier. Phone the carrier about urgent orders.
3. Don't rebuild the report with a later date while the data is missing.
4. When the missed events arrive, your technical owner puts them in the tracking file, updates the as-of date in the README, and runs `python -m api.load` then `python -m api.report`. Loading the same events twice is safe.
5. Check that the newest event time is current, then review the stalled and late lists again.

## If quarantined rows pile up

**Act when:** one load adds more than 10 new rows to the Quarantine tab, or a rejected row has waited 5 working days. The first load of the sample data rejected 16, so it would have triggered this.

1. Open the Quarantine tab and group the rows by reason. One repeated reason usually means a source system changed its format.
2. Send the reason and the row to whoever owns that system, and have it fixed there.
3. Reload. A corrected row is accepted if its ID has not been loaded before.
4. If it reuses an ID already loaded with different details, it is rejected again. Your technical owner has to decide which version is right and correct the stored record.
5. Old rejected rows stay in the list after a fix, so record what has been dealt with.

## How your team can use it

- The work queue lists every problem, biggest amount first.
- Click a row to see the order, tracking and invoice side by side, with the mismatches highlighted.
- Filter by carrier, customer tier or problem type.
- The Quarantine tab lists 16 rows we couldn't load, each with the reason. Someone should fix these at the source.
- Two draft emails are ready: a dispute to FFX about ORD-1052 and an apology for ORD-1024. Neither has been sent. Don't send the dispute until the status of ORD-1052 is confirmed.

## What it does not do yet

- It doesn't update itself. Someone has to load new files and rebuild the report.
- The Approve, Resolve and Escalate buttons are a demonstration. They don't pay, dispute or contact anyone.
- Anyone with the link can open it. It needs a login before real data goes in.
- Refund claims are loaded but not counted in the totals.
- A changed record is not applied. The first version is kept and the new one goes to quarantine.
- A renamed carrier or rate column in a source file loads as blank, with no warning.

## What we need from you

1. The real penalty terms for each customer tier.
2. How far above the agreed rate an invoice can go before you'd dispute it. We assumed 5%.
3. The correct value of ORD-1003, and the true status of ORD-1018 and ORD-1052.
4. What happened with refund claim INV-5054.
5. Exchange rates you want used. We assumed 1 EUR = 1.10 USD and 1 GBP = 1.27 USD.
6. A named owner for the work queue.
