# Swiftship-IT

<img src="web/public/brand/swiftship-logo-readme.png" alt="SwiftShip Logistics" width="420">

Finds where SwiftShip Logistics is losing money by comparing its orders, carrier tracking and invoices.

[![Live site](https://img.shields.io/badge/live-swiftship--it.vercel.app-2563eb)](https://swiftship-it.vercel.app)
[![Tests](https://img.shields.io/badge/tests-156_passed%2C_1_skipped-brightgreen)](tests/)

The test badge records a local run on 30 Dec 2026. It does not update by itself.

[![Live demo](https://img.shields.io/badge/Live_demo-Open_the_dashboard-2563eb?style=for-the-badge)](https://swiftship-it.vercel.app)

No login or key is needed. The page opens on the loaded data. Its demo buttons change a copy only.

## Video walkthrough

https://github.com/user-attachments/assets/351dabf2-8471-4aa9-9b5a-3c27b7603bb1

## At a glance

| Measure | Value |
|---|---|
| Total at risk | $6,431.95 |
| Value exposed | $56,318.45 |
| SLA breach rate | 13 of 41 (31.7%) |
| Overcharges | 15 |
| Quarantined records | 16 |

- **At risk:** late-delivery penalties, overcharges and invoices with no matching order.
- **Value exposed:** the order or invoice value touched by a problem. It is not all lost money.
- **SLA** (service level agreement): the promise to deliver by a set time.
- **Quarantine:** the holding list for rows that could not be loaded, each with its reason.

The data is made up for this project. It is messy on purpose.

## How it works

```mermaid
flowchart LR
    ERP["ERP orders"] --> L["Loader"]
    TRK["Carrier tracking"] --> L
    INV["Invoices"] --> L
    L -->|bad rows| Q["Quarantine"]
    L -->|good rows| R["Reconciliation"]
    Q --> D["Dashboard"]
    R --> D
```

- **ERP:** the company's order system.
- **Loader:** reads the files and cleans each row. Loading the same files twice adds nothing.
- **Reconciliation:** compares the three sources and lists what does not match.

## What the four exception types mean

An exception is a problem that needs a person to look at it.

| Type | In plain words | Rows | At risk |
|---|---|---|---|
| SLA breach | The order arrived late, or is still not there after the promised time. | 13 | $3,204.40 |
| Billing overcharge | The bill is more than 5% over the agreed rate, is a second bill, or is for a cancelled order. | 15 | $2,199.55 |
| Stalled shipment | The parcel is on its way but has had no update for over 48 hours. | 6 | $0.00 |
| Orphan or conflict | A record has no matching order, or two records disagree. | 17 | $1,028.00 |

Stalled shipments count $0.00 because no penalty or bill is tied to the stall itself.
Their value exposed is $29,442.00.

## Top three fixes

Ranked by money at risk.

| Rank | Fix | At risk | Orders |
|---|---|---|---|
| 1 | Cut SLA penalties on late deliveries | $1,951.07 | 9 |
| 2 | Deliver the shipments already past their promise | $1,253.33 | 4 |
| 3 | Find the order behind unmatched invoices | $1,028.00 | 5 |

## Diagnosis on each exception

Open an exception to read a short diagnosis: what happened, the figures and the next step.
The tag on the card says who wrote it.

- **LLM:** Gemini wrote it, and it passed the grounding check.
- **Template:** built from the same record. Used when there is no key, when the call fails or
  takes too long, or when the check fails. The server log says which.

The check ([api/diagnosis.py](api/diagnosis.py)) rejects any dollar figure, date, time, ID or
count that is not in the exception's record. It does not check that a sentence uses a value
correctly: a text that swaps "at risk" and "value exposed" would pass.

To turn Gemini on, put `GEMINI_API_KEY` in `.env`. `LLM_MODEL` picks the model
(default `gemini-3.5-flash-lite`). That sends the exception's record to Google.
Each time a card is opened makes one call.

## Screenshots

![Dashboard](docs/screenshots/dashboard.png)

![One exception with its three records side by side](docs/screenshots/detail.png)

## Run it locally

You need Python 3.14, Node 22.12 or newer, and an empty Postgres database.
Use Git Bash, macOS or Linux. Windows PowerShell 5.1 does not accept `&&`.

First create a file named `.env` in the project folder with your database address:

```
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
```

Git ignores `.env`, so it is never committed. Then run:

```bash
pip install -r requirements.txt
python -m api.init_db && python -m api.load && python -m api.report
npm --prefix web ci && npm --prefix web run build
uvicorn app:app
```

Then open http://localhost:8000.

## Assumptions to confirm with SwiftShip

These are **assumptions, not contract terms**. The brief does not give them.

The code reads the next five lines, so keep their wording. Change a value here to change it.

- As-of date: 2026-12-15 12:00 UTC
- SLA penalty, Enterprise: 10% of order value
- SLA penalty, Standard: 5% of order value
- Carrier reply window: 5 working days
- Customer update window: 3 working days

The "as-of date" is the moment treated as now. UTC is the standard world clock.

These are set in the code, not here:

- Overcharge tolerance: 5% above the agreed rate ([api/reconcile.py](api/reconcile.py)).
- Currency rates: 1 EUR is 1.10 USD, and 1 GBP is 1.27 USD ([api/fx.py](api/fx.py)).

## Known limits

- **Renamed columns are ignored.** A renamed carrier or agreed-rate column loads as blank,
  with no warning. The demo feed checks column names. The main loader does not.
- **Changed rows are not applied.** The loader keeps the first version of a row.
  A later version with the same ID goes to quarantine.
- **The demo is shared and resets.** All visitors see the same demo copy.
  Any of them can press Reset demo, which clears it.
- **Disputed and credited are $0.00.** There is no dispute data.
  The data has refund claims, but the rules do not use them yet.

## Read more

- [Root causes](docs/root-causes.md): the three costliest single cases.
- [Customer emails](docs/emails.md): two drafts, filled from the database with no AI model.
- [Part A notes](docs/part-a-notes.md): loading messy data.
- [Part B notes](docs/part-b-notes.md): the matching and money rules.
- [Dashboard notes](docs/designs/live-dashboard.md): the plan the screen was built from.
