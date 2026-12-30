# Build the live SwiftShip dashboard

## ELI5
The live page today is a bare list of four lines. We replace it with a real dashboard. It shows the money, the SLA breach rate and the bad records. You can filter by carrier, customer tier and exception type. Click a problem and you see what the order system, the tracking system and the invoices each say, with the disagreeing fields marked. Python and SQL work out every number. The page only shows them. The loader and the reconciliation rules do not change.

## Before → after
- Before: one page with "as of", at risk, disputed and credited.
- After: money cards, KPIs, a money-flow picture, a work queue sorted by dollars, a side-by-side record view and a Quarantine tab.

## Why it matters
The reviewer opens one link, with no login, and judges Parts A and B by what is on that screen.

## What caused this work
Step 11 of the brief. The live page was deliberately left bare in the last commit.

## Big decisions
1. **SLA breach rate.** Pick: late orders divided by orders that are due (delivered, or the promised time has passed) = 13 of 41 today. The other choice, all active orders (13 of 53), counts shipments that cannot be late yet and makes the rate look better. The screen shows both counts next to the percent.
2. **Flow picture and Quarantine tab.** CLAUDE.md lists both under "Screen"; the Step 11 bullets do not. Pick: build both now.
3. **What filters change.** Pick: carrier and tier change every figure except the quarantined count. Exception type changes the money cards and the work queue only. Orphans have no tier, so picking a tier hides them; the screen says so.
4. **Disputed and credited.** Pick: keep $0.00 with "no dispute data yet". The data holds 6 refund claims, but using them would change the reconciliation rules.
5. **Where the frontend is built.** Pick: Vercel builds it on deploy. If a preview deploy shows that the Python build has no Node, commit the built files instead and say so.
6. **UI components.** Owner's call (30 Dec): plain Tailwind components, not Astryx. The cards, table, tabs, selectors, badges and record panel are built with Tailwind and Motion only. This drops a beta dependency and the `@stylexjs/stylex` peer, the Astryx CSS layer ordering and the Astryx CLI step.
7. **Publishing records.** Pick: show the synthetic order, tracking, invoice and rejected rows to anyone with the link. The side-by-side view needs this. The database login the site uses gets read access to 4 more tables.
8. **Bigger outcome (recommended off):** let an ops person mark an exception disputed or credited, so those two figures become real. Takes a new table, write endpoints and a login.

## Implementation plan

The problem: the results exist only in the database and a terminal report. The one idea: the server sends ready-to-show text and layout weights, so the page holds no rules and no money math. Added: one Python module with three read endpoints, and one React app in `web/`. Deleted: `public/index.html` and `/api/summary`, which the dashboard replaces.

### Files
| File | Change |
|---|---|
| `api/dashboard.py` (new) | SQL queries, KPI numbers, mismatch marking, money formatted with the existing `usd()` |
| `app.py` | `GET /api/dashboard?carrier=&tier=&type=`, `GET /api/exceptions/{id}`, `GET /api/quarantine`; serve `web/dist` with `app.frontend("/", directory="web/dist", check_dir=False)` |
| `web/` (new) | Vite, React 19, Tailwind 4, Motion, `package-lock.json`. Plain Tailwind components, no Astryx |
| `vercel.json` | `buildCommand: cd web && npm ci && npm run build` |
| `scripts/create_read_role.py` | add `orders`, `tracking_events`, `invoices`, `quarantine` to the read grants, then run it against the live database |
| `.vercelignore`, `.gitignore` | keep `web/node_modules` and `web/dist` out |
| `tests/test_app.py`, `tests/test_dashboard.py` | see Tests |
| `README.md`, `docs/part-b-notes.md` | how to run it; remove "no screen yet" |
| `public/index.html` | delete |

Not touched: `api/ingest.py`, `api/parsers.py`, `api/load.py`, `api/reconcile.py`, `api/schema.sql`.

### What the screen shows, top to bottom
1. Three money cards: at risk, disputed, credited. Value exposed is a smaller line under at risk, never added to it.
2. KPIs: total at risk, SLA breach rate (split Enterprise and Standard), overcharges found (count and dollars), quarantined records.
3. Flow (built last, after the Must-haves pass): 3 systems → 4 exception types → top 3 fixes. System-to-type lines only show which systems each check reads, with no width by dollars (a dollar cannot honestly be split between two systems). Type-to-fix lines get a width weight from the server.
4. Filters: carrier, tier, exception type.
5. Tabs: **Work queue** (sorted by at risk, then value exposed, in SQL) and **Quarantine** (source, exact reason, raw record).
6. Click a queue row: ERP, tracking and invoice records side by side. On a phone they stack.

### Mismatch marking (server side, chosen by the stored reason)
| Reason | Marked |
|---|---|
| above_contract | ERP contracted rate, invoice amount |
| billed_cancelled | ERP status, invoice amount |
| billed_twice | the first charge and the flagged charge |
| late_delivered | promised time, delivered time |
| late_undelivered | promised time, last tracking event |
| no_update_48h | last tracking event time and status |
| status_conflict | the Delivered event and what contradicts it |
| orphan_invoice, orphan_tracking | the order ID; the ERP column says "no record" |

An invoice carrier that differs from the ERP carrier is also marked.

### Steps
1. `api/dashboard.py`, endpoints and their tests.
2. `web/`: Vite + React 19 + Tailwind 4 + Motion. Build the Must-haves first — money cards, KPIs, filters, work queue, side-by-side record view, Quarantine tab. The flow picture comes last, only after the Must-haves pass.
3. Run locally and check loading, empty, error and finished states in a headless browser, on wide and phone widths.
4. Preview deploy to prove the Vercel build.
5. `/review`, fix proven problems, ask you about design choices.
6. `pytest`, paste full output. Run the read-grant script. Commit "Build the live dashboard", push, deploy to production, open the live URL while logged out.

### Failures
| What fails | What the user sees |
|---|---|
| Database unreachable | 503, "could not be read"; no error detail, no $0.00 |
| Report not built | 503 naming `python -m api.report` |
| No rows match the filters | "No exceptions match these filters" |
| Exception ID gone after a rebuild | 404, "the report was rebuilt, reload" |
| Unknown exception type in the URL | 422 |
| Vercel build lacks Node | caught by the preview deploy, before production |
| Read grant missing | caught by opening the live URL; fix is the grant script |

### Tests
- Unfiltered totals and top 3 equal `build_report` (one source of truth).
- Each filter and a combination match a direct SQL sum.
- Breach rate numerator and denominator on the seed data.
- Queue order; no `_cents` number leaves the API.
- Mismatch marking, one case per reason, no database.
- Quarantine lists all 16 rejected rows; empty report gives 503; database errors hide the detail.
- `web/src` types in no dollar figure and reads no cents field.
- `npm run build` succeeds.

### Prior art & build-vs-reuse

**Q1. What already exists?** Here: `build_report()` (totals, carriers, top 3), `usd()`, `FIX_TEXT`, `get_connection()`, the throwaway-schema test fixture, the read-only login script. There is no screen. Outside: FastAPI's `app.frontend()`, Vercel's build command, Astryx components.

**Q2. Candidates**
| Candidate | Verdict | License | Upkeep | Security and operational fit |
|---|---|---|---|---|
| `build_report`, `usd`, `FIX_TEXT` | reuse | own code | current | already tested |
| `app.frontend()` | reuse | MIT (FastAPI) | installed version 0.170.4 has it | API routes win over files |
| Astryx 0.7.36 | skip (owner's call 30 Dec) | MIT | pushed 2026-12-30; beta, 728 open issues | a beta 0.x dependency; plain Tailwind avoids it |
| Vercel Services | skip | hosted | beta | more setup for one frontend |

**Q3. Strongest evidence against.** Astryx is a 0.x beta, its Tailwind recipe is written under Next.js, and Vercel's docs do not say npm is available to a Python build. Hence the plain-HTML fallback and the preview deploy.

**Q4. What the research changed**
| Decision | Changed (yes/no) | Origin | Note |
|---|---|---|---|
| Serve the built app with `app.frontend()` | yes | external primary source | replaces a hand-written "/" route and assets mount |
| Build on Vercel with `buildCommand` | no | engineering judgment | Unchanged (justified): docs allow the command but leave npm unconfirmed |
| Drop Astryx for plain Tailwind | yes | owner decision 30 Dec | removes the beta dependency, its `@stylexjs/stylex` peer and the CSS layer ordering |

External decision shifts: 1 (the `app.frontend()` serving approach)

**Q5. Where I stopped.** 1 pass. Calls: 0 searches, 3 verification, 8 substantive, 0 failed. Sources that changed a decision: 3 (Vercel FastAPI page, npm registry, Astryx core README). The rest only confirmed or left a gap open.
Invariance check: would another pass flip a disposition, license constraint or architectural fork? no, because the open questions (npm on Vercel, component behaviour) are settled by building and previewing, not by more reading.

| Candidate | Kind | Claim Status | URL | HTTP | Cited As Spec | API Fields |
|---|---|---|---|---|---|---|
| Vercel FastAPI | spec_or_doc | verified_live | https://vercel.com/docs/frameworks/backend/fastapi | 200 | yes | - |
| Vercel Python runtime | spec_or_doc | verified_live | https://vercel.com/docs/functions/runtimes/python | 200 | yes | - |
| Vercel build image | spec_or_doc | verified_live | https://vercel.com/docs/builds/build-image | 200 | yes | - |
| Vercel vercel.json | spec_or_doc | verified_live | https://vercel.com/docs/project-configuration/vercel-json | 200 | yes | - |
| Astryx repo and license | repo_license | verified_live | https://github.com/meta/astryx | 200 | no | default_branch=main license.spdx_id=MIT |
| Astryx core README | spec_or_doc | verified_live | https://github.com/meta/astryx/blob/main/packages/core/README.md | 200 | yes | - |
| Astryx component index | spec_or_doc | verified_live | https://astryx.atmeta.com/components | 200 | no | - |
| npm registry entry | spec_or_doc | verified_live | https://registry.npmjs.org/@astryxdesign%2fcore | 200 | yes | - |

### Alternatives
- **Extend the plain HTML page:** no build step, but the request and CLAUDE.md name React, Vite, Tailwind, Motion and Astryx.
- **Vercel Services (beta):** two services in one project; more setup than one build command.
- **Filter and sum in the browser:** fewer requests, but breaks the money rule.
- **Commit built files:** no Vercel build risk, but noisy diffs that can go stale; kept as the fallback.

### Trade-offs
- Each filter change is a request to the database. Fine at this size.
- The page gains a Node toolchain and a beta component library.
- Dashboard queries sit beside `report.py`; a test holds them equal.

### What can't be undone
The synthetic records become readable by anyone with the link, and may be cached or copied while public. No real customer data is involved. The extra database read access can be revoked.

### What's still uncertain
- Whether Vercel's Python build has Node and npm. Its FastAPI and Python docs do not say. Settled by the preview deploy; the committed-build fallback covers a "no".

## Review record
- Owner, 30 Dec: approved with changes. A2 (no Day-one table). Plain Tailwind components, not Astryx. Flow picture built last, after the Must-haves pass. SLA breach rate late-over-due (13/41), both counts shown — already the pick.
- No other model read the plan: no model from another family is configured here (codex CLI not on PATH, OPENAI_API_KEY unset). Thinking was one pass by the author.
