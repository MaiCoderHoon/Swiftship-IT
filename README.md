# Swiftship-IT

Reconciles SwiftShip Logistics ERP, carrier tracking and billing data and shows where the money is going.

## Part A: messy data in safely
Seed data, a loader that is safe to run twice, and a quarantine table. See [docs/part-a-notes.md](docs/part-a-notes.md).

## Part B: reconcile
Run `python -m api.report`. Rules and assumptions are in [docs/part-b-notes.md](docs/part-b-notes.md).

## Part C: diagnosis and emails
Run `python -m api.documents`. It writes [docs/root-causes.md](docs/root-causes.md) and [docs/emails.md](docs/emails.md)
from the database, using fixed templates and no LLM. `python -m api.figure_check` checks every ID and dollar figure in both, and that no email has a date after the as-of date.

## Assumptions
The brief does not give these values, so they are **assumptions to confirm with SwiftShip**.
The code reads them from this list, so change them here only.

- As-of date: 2026-12-15 12:00 UTC
- SLA penalty, Enterprise: 10% of order value
- SLA penalty, Standard: 5% of order value
- Carrier reply window: 5 working days
- Customer update window: 3 working days
