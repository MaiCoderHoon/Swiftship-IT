# Part B notes: reconcile and size the money

Run `python -m api.report`. It rebuilds the `exceptions` table from the three systems and prints the totals.
All sums are in whole cents, in Python and SQL. The as-of date and SLA penalty rates are in the README's Assumptions section.

## Rules
| Type | Reason | Value exposed | At risk (counted) |
|---|---|---|---|
| SLA breach | delivered after the promise, or not delivered and the promise has passed | the penalty | the penalty |
| Stalled shipment | never delivered, last event (by time) is in transit and older than 48h | order value | 0 |
| Orphan or conflict | event after "Delivered" says otherwise, or a Cancelled order was delivered | order value | 0 |
| Orphan or conflict | invoice for an order not in the ERP | invoice amount | invoice amount |
| Orphan or conflict | tracking for an order not in the ERP | 0 (no money is known) | 0 |
| Billing overcharge | more than 5% above the contracted rate | amount above the rate | same |
| Billing overcharge | second charge for a shipment, or any charge for a cancelled order | whole invoice | same |

The penalty is a percentage of order value by customer tier, rounded half up to whole cents.

## Never counted twice
- An order has at most one SLA row, so its penalty is counted once.
- Stalled and status conflicts count nothing until there is a claim or invoice for the problem.
- Each invoice gets at most one row (order not found, then cancelled, then duplicate, then above contract).
- A penalty and an overcharge are different money, so one order can have one of each.
- Value exposed is not money lost. Do not add it to money at risk.

## Assumptions (the brief does not give these)
- The penalty rates (see README). No penalty schedule was given.
- The penalty applies to every late Active order, delivered or not.
- An orphan invoice counts because the invoice is already there. The ordinary carrier invoice on a
  stalled or conflicted order does not count: it is not a claim about the problem.
- 5% tolerance over the contracted rate. An order with no contracted rate is not checked for overcharge.
- The first charge (by invoice date) is the real one; later charges are duplicates.

## Not done yet
- Disputed and credited show $0. No dispute status is recorded. The data does hold `refund_claim`
  invoices, which are not yet used.
- No API or screen for these results yet.
