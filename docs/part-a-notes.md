# Part A notes: messy data in safely

## What the loader does
- Reads 5 files (ERP CSV and JSON, tracking JSON, invoice JSON and CSV) and turns each field into a clean value: UTC time, whole USD cents.
- Skips an exact repeat of a loaded row and counts it as a duplicate. Quarantines a row that reuses an ID with different content (first row wins).
- Quarantines any row it cannot read, with the exact reason. It never drops a row silently: `read = inserted + duplicate + quarantined`.
- Loads each file in one transaction, so a failure loads nothing from that file. Orphans (no ERP order) are loaded so Part B can flag them.

## The seed data
Rows per file: `erp_orders.csv` 54, `erp_orders.json` 10, `tracking_events.json` 221, `invoices.json` 40, `invoices.csv` 38.
Valid and unique: 56 orders, 208 tracking events, 68 invoices.

Faults planted: 8 duplicate webhooks (same event ID), events out of order for 23 orders, 5 timestamp styles and 4 amount styles (`$1,234.50`, `EUR 110.20`), 8 orphan events and 5 orphan invoices, 2 ERP rows with no carrier, 3 IDs reused with different content, 13 unreadable rows.

## The two load runs
Run in a scratch schema on the Neon database, with the same code and data (`python -m api.load`). Output copied as printed.

```
Run 1
erp_orders.csv         read   54  inserted   46  duplicate   3  quarantined   5
erp_orders.json        read   10  inserted   10  duplicate   0  quarantined   0
tracking_events.json   read  221  inserted  208  duplicate   8  quarantined   5
invoices.json          read   40  inserted   40  duplicate   0  quarantined   0
invoices.csv           read   38  inserted   28  duplicate   4  quarantined   6

Run 2
erp_orders.csv         read   54  inserted    0  duplicate  49  quarantined   5
erp_orders.json        read   10  inserted    0  duplicate  10  quarantined   0
tracking_events.json   read  221  inserted    0  duplicate 216  quarantined   5
invoices.json          read   40  inserted    0  duplicate  40  quarantined   0
invoices.csv           read   38  inserted    0  duplicate  32  quarantined   6
```

## Quarantine: 16 rows
The same 16 rows after run 1 and after run 2 (a repeat adds no row).

| Reason code | Rows | Example |
|---|---|---|
| `conflicting_duplicate` | 3 | `order_id 'ORD-1003' was already loaded with different content` |
| `missing_id` | 3 | `order_id: value is empty` |
| `bad_date` | 3 | `timestamp: cannot parse 'sometime last week'` |
| `bad_amount` | 2 | `amount: cannot read an amount from 'N/A'` |
| `bad_tier` | 1 | `customer_tier 'Premium' is not one of ['Enterprise', 'Standard']` |
| `unknown_status` | 1 | `status 'Teleported' is not one of [...]` |
| `missing_order_id` | 1 | `order_id: value is empty` (tracking event) |
| `unknown_currency` | 1 | `currency 'XYZ' has no rate (known: ['EUR', 'GBP', 'USD'])` |
| `negative_amount` | 1 | `amount: '-50.00' is negative` |

## What "safe to run twice" means
Loading the same files again adds no rows to `orders`, `tracking_events`, `invoices` or `quarantine`. Only `load_batches` grows, one log row per file per load. Check:

```sql
SELECT (SELECT count(*) FROM orders) AS orders, (SELECT count(*) FROM tracking_events) AS events,
       (SELECT count(*) FROM invoices) AS invoices, (SELECT count(*) FROM quarantine) AS quarantine;
```
After run 1 and again after run 2 this returned 56, 208, 68, 16 (after run 2, `load_batches` held 10 rows).

## Known limits
- **Assumed:** slash dates are day/month; times with no zone are UTC; fixed rates EUR 1.10 and GBP 1.27 (the brief gives none); a missing carrier is stored as NULL ("Unassigned"); the contracted rate comes from an ERP `contracted_rate` column; "now" for Part B is fixed at 2026-12-15 12:00 UTC. The data is synthetic.
- **Not yet checked on the live site:** there is no deployed site yet. The loader has only been run from the command line, not from the API or Vercel.
- Existing rows are read back on every load to spot duplicates. That is fine at this size, not for millions of rows.
