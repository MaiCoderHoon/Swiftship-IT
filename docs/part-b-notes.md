# Part B notes: reconcile and size the money

Run `python -m api.report`. It rebuilds the `exceptions` table from the three systems and prints the totals.
All sums are in whole cents, in Python and SQL. The as-of date is the `As-of date:` line in the README.

## Rules
| Type | Reason | Exposure |
|---|---|---|
| SLA breach | delivered after the promise, or not delivered and the promise has passed (tier stored) | order value |
| Stalled shipment | never delivered, last event (by time) is in transit and older than 48h | order value |
| Orphan or conflict | event after "Delivered" says otherwise, or a Cancelled order was delivered | order value |
| Orphan or conflict | invoice for an order not in the ERP | invoice amount |
| Orphan or conflict | tracking for an order not in the ERP | 0 (no money is known) |
| Billing overcharge | more than 5% above the contracted rate | amount above the rate |
| Billing overcharge | second charge for a shipment, or any charge for a cancelled order | whole invoice |

## Never counted twice
- `exposure_cents` is the money tied to the problem. `counted_cents` is what is added to totals.
- An order's value is counted once, on the first of: status conflict, SLA breach, stalled.
- Each invoice gets at most one row (order not found, then cancelled, then duplicate, then above contract).
- Order value and invoice money are different losses, so one order can have one counted row of each.

## Assumptions (the brief does not give these)
- An at-risk SLA, stalled or conflicted shipment puts its **whole order value** at risk. No SLA penalty
  schedule was given, so this is an upper bound, not a forecast of credits owed.
- 5% tolerance over the contracted rate. An order with no contracted rate is not checked for overcharge.
- The first charge (by invoice date) is the real one; later charges are duplicates.
- Refund claims are not billing errors and are not counted here.

## Not done yet
- The separate "disputed" and "credited" figures.
- No API or screen for these results yet.
