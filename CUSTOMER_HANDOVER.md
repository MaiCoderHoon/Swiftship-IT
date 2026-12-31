# SwiftShip Logistics: where the money is leaking

**For:** VP Operations · **Figures as of:** 15 December 2026, 12:00 UTC · **Dashboard:** https://swiftship-it.vercel.app

## Summary

We compared your orders, carrier tracking and carrier invoices. We found 51 problems with $6,431.95 at risk. The data in this build is made up and deliberately messy, so these figures don't describe your real business yet.

| Problem | Cases | At risk |
|---|---|---|
| Late against the delivery promise | 13 | $3,204.40 |
| Carrier overcharges | 15 | $2,199.55 |
| Records that don't match each other | 17 | $1,028.00 |
| Shipments with no update for over 48 hours | 6 | $0.00 |

The dashboard also shows $56,318.45 of value exposed: everything these problems touch, not money lost. Disputed and credited show $0.00: nothing records them.

## Monthly savings opportunity

You could save about $2,200 a month. Treat this as an estimate. Scaled to 30 days, about $4,500 is at risk ($2,200 in late penalties, $2,300 in billing problems), and we assume you can prevent half (not yet measured). The estimate also assumes the 43 days of data (2 November to 15 December 2026) are typical, and late penalties of 10% of order value for Enterprise and 5% for Standard. SwiftShip's own estimate is $18,000 a month. Made-up data can't confirm or rule out that figure.

## What to do first

**1. Cut late-delivery penalties.** 13 of the 41 orders due missed their promise (31.7%): 6 of 22 Enterprise, 7 of 19 Standard. Nine already delivered late carry $1,951.07. Four not yet delivered carry $1,253.33, and you can still act on those.

- ORD-1046 (Enterprise, BAR), $565.25: due 14 December 04:00 UTC, not delivered, marked delayed.
- ORD-1022 (Enterprise, ZPH), $343.75: due 13 December 10:00 UTC, not delivered, marked delayed.
- ORD-1024 (Enterprise, FFX), $399.80: 19 hours late. Check refund claim INV-5054 ($599.70, 14 December) before offering credit.
- ORD-1003 (Standard, BAR), $396.43: a second copy values it at $99,999.00, not $7,928.50. We kept the first copy. If the second is right, the penalty is far larger.

**2. Stop paying bills you shouldn't.** $2,199.55 across 15 invoices, including:

- Billed twice: ORD-1051 ($297.46) and ORD-1036 ($273.88).
- Above the agreed rate: ORD-1040, billed $510.65 against $364.75, so $145.90 too much.
- Billed although cancelled: ORD-1052 ($322.28) and ORD-1018 ($262.99). Confirm both first. Tracking shows ORD-1018 delivered on 21 November and ORD-1052 picked up on 30 November with no delivery recorded. If either shipped, the charge may be fair.

**3. Trace five invoices with no order** ($1,028.00): ORD-9200 ($249.00), ORD-9201 ($87.00), ORD-9202 ($251.00), ORD-9203 ($235.00) and ORD-9204 ($206.00). Hold payment until someone can say what they are for. The other 12 mismatched records carry no money at risk.

**Also chase the six stalled shipments.** They hold $29,442.00 of order value, so ask carriers for a status now. They count as $0.00 at risk, as a missing update has no penalty or bill.

## Your first four weeks

| When | What happens |
|---|---|
| Day 1 | Chase ORD-1046 and ORD-1022. Hold the five unmatched invoices. Check ORD-1003, ORD-1018 and ORD-1052. Name owners |
| Week 2 | Send penalty terms and a dispute limit. Dispute the overcharges that hold up. Chase stalled shipments |
| Week 3 | Add a login. Connect one real carrier feed and your order export. Fix quarantined rows |
| Week 4 | Review targets on real data. Decide on more carriers and a daily load |

## Proposed 30-day targets

| Measure | Today | Day 30 | Owner |
|---|---|---|---|
| Due orders late against promise | 31.7% | Under 20% | Operations manager |
| Invoices decided in 5 working days | Not tracked | 100% | Finance lead |
| Invoices with no order still untraced | 5 | 0 | Finance lead |
| Stalled, no answer in 1 working day | 6 stalled | 0 | Carrier manager |
| Quarantined over 5 working days | Not tracked | 0 | Data owner |

The dashboard can't filter by date, so work out the 30-day late rate separately.

## If a carrier feed goes down

You'll see a load add no tracking events, or a newest event that is unusually old. Shipments may then look stalled or late when they are not.

1. Ask the carrier when it will resend, and don't move the report date forward. Until then, send no apologies, disputes or credits based on its tracking. Phone them about urgent orders.
2. When the events arrive, your technical owner adds them to the tracking file, updates the as-of date in the README, and runs `python -m api.load` then `python -m api.report`. Loading twice is safe. Then check the newest event time and review the stalled and late lists.

## If quarantined rows pile up

Act when one load adds over 10, or a row has waited 5 working days (the first load rejected 16).

1. Group rows by reason. One repeated reason usually means a source system changed its format.
2. Have that system's owner fix the rows, then reload.
3. A row that reuses a loaded ID with different details is rejected again. Your technical owner decides which version is right. Old rows stay listed after a fix, so record what you've dealt with.

## Using the tool

- The work queue lists every problem, biggest first. Click one to compare records.
- Each problem has a diagnosis from Google Gemini (which receives that record) or a template. Check its wording.
- Unsent drafts: an FFX dispute (ORD-1052, confirm its status first) and an apology (ORD-1024).

**Limits:** no automatic updates. Approve, Resolve and Escalate are demonstrations only. Anyone with the link can open it. Refund claims are loaded but not counted. Changed records are quarantined, not applied. Renamed carrier or rate columns load blank without warning.

## What we need from you

Penalty terms per tier, your dispute limit (we assumed 5%) and exchange rates (we assumed 1 EUR = 1.10 USD, 1 GBP = 1.27 USD), the facts on ORD-1003, ORD-1018, ORD-1052 and INV-5054, and a queue owner.
