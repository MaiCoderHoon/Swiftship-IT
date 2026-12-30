# Swiftship-IT

Reconciles SwiftShip Logistics ERP, carrier tracking and billing data and shows where the money is going.

## Part A: messy data in safely
Seed data, a loader that is safe to run twice, and a quarantine table. See [docs/part-a-notes.md](docs/part-a-notes.md).

## Part B: reconcile
Run `python -m api.report`. Rules and assumptions are in [docs/part-b-notes.md](docs/part-b-notes.md).

## Assumptions
The brief does not give these values, so they are **assumptions to confirm with SwiftShip**.
The code reads them from this list, so change them here only.

- As-of date: 2026-12-15 12:00 UTC
- SLA penalty, Enterprise: 10% of order value
- SLA penalty, Standard: 5% of order value
