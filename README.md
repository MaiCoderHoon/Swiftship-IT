# Swiftship-IT

Reconciles SwiftShip Logistics ERP, carrier tracking and billing data and shows where the money is going.

## Part A: messy data in safely
Seed data, a loader that is safe to run twice, and a quarantine table. See [docs/part-a-notes.md](docs/part-a-notes.md).

## Part B: reconcile
Run `python -m api.report`. Rules and assumptions are in [docs/part-b-notes.md](docs/part-b-notes.md).

## Part C: diagnosis and emails
Run `python -m api.documents`. It writes [docs/root-causes.md](docs/root-causes.md) and [docs/emails.md](docs/emails.md)
from the database, using fixed templates and no LLM. `python -m api.figure_check` checks every ID and dollar figure in both, and that no email has a date after the as-of date.

## The live dashboard
A React + Vite dashboard (in [web/](web/)) served by the same FastAPI app. It only displays
figures; every dollar is summed in SQL / Python ([api/dashboard.py](api/dashboard.py)).

- KPIs: total at risk, SLA breach rate (late over due, split by tier), overcharges found, quarantined records.
- Money at risk, disputed and credited shown as three separate figures.
- Filters: carrier, customer tier, exception type.
- Click an exception for the ERP, tracking and invoice records side by side, with mismatches highlighted.
- A Quarantine tab and a 3-systems → 4-exceptions → top-3-fixes flow.

Run locally:

```
uvicorn app:app              # the API on :8000
cd web && npm install && npm run dev   # the dashboard on :5173, proxying /api to :8000
```

Build for production (what Vercel runs): `cd web && npm ci && npm run build` → `web/dist`,
which the app serves at `/`. The live app uses the `swiftship_read` login; run
`python -m scripts.create_read_role` once to create the demo tables and grant access.

## Demo buttons
The page opens on the real data. The demo buttons change a copy of it, shown under **Demo**.

- **Fix and replay** (Quarantine tab): edit a rejected record and run it again.
- **Simulate dirty feed**: add a new messy batch made in code ([api/feed.py](api/feed.py)). A known
  renamed column is mapped; an unknown one quarantines every row of that file with the reason.
- **Approve / Resolve / Escalate** (inside an exception): one row each in the action log.
  They do not change any money figure.
- **Reset demo**: empty the demo tables, including the action log.

The web app can write only `demo_feed_rows`, `demo_quarantine_fixes` and `demo_actions`; the real
tables are SELECT-only for it, which the database enforces. To show new figures,
[api/demo.py](api/demo.py) copies the data into temporary tables, applies the demo changes with the
same loader and rules, and rolls it all back. That needs Neon's direct (not pooled) connection.

Anyone with the link can press these, so they stop at 5 feed batches, 50 fixes, 200 actions and
200 characters per field. The demo is shared by all visitors.

Note: the loader itself reads columns by name and ignores extra ones, so a renamed `carrier` or
`contracted_rate` column in a real file would load as blank without a warning. The demo feed
checks column names first; `python -m api.load` does not.

## Assumptions
The brief does not give these values, so they are **assumptions to confirm with SwiftShip**.
The code reads them from this list, so change them here only.

- As-of date: 2026-12-15 12:00 UTC
- SLA penalty, Enterprise: 10% of order value
- SLA penalty, Standard: 5% of order value
- Carrier reply window: 5 working days
- Customer update window: 3 working days
