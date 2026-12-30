# Three stretch items: replay a bad record, take a dirty feed, log actions

## ELI5
The public page only reads today. We add three things a visitor can try: fix a rejected record and run it again, press a button that sends in a new messy batch, and press Approve, Resolve or Escalate on a problem. The real tables are never written, and the database itself refuses if the code tries. What a visitor changes is saved in three new tables whose names start with demo_. To show new figures, the app makes a short-lived private copy of the data, adds the changes, and runs the same loader and the same rules on that copy. The copy is thrown away after each request. The page opens on the real figures; the changed ones sit under a Demo switch. A Reset demo button empties the three demo_ tables.

## Before → after
- Before: a read-only dashboard.
- After: a Live / Demo switch, "Fix and replay" on each quarantined row, "Simulate dirty feed", "Reset demo", three action buttons on each exception, and an action log. Each change shows before and after totals.

## Why it matters
It shows the reviewer that the pipeline handles new bad data, not only the seed files.

## What caused this work
Step 12 of the brief. The Must-have screen shipped in "Build the live dashboard".

## Big decisions
1. **Where the loader writes.** Pick: temporary tables that are thrown away after each request; the demo_ tables keep only what the visitor changed. The unchanged `load_file()` and `reconcile()` were tried this way under the public login: fixing one row moved at-risk from $6,431.95 to $6,456.95, and a write to the real `orders` table was refused. Other choice: permanent demo copies of all six tables. That needs the public login to get the right to create tables, or a second copy of the reconcile code.
2. **Who shares the demo.** Pick: one demo shared by all visitors, with the page opening on Live, so nobody else's changes move the headline figures. Other: a private demo per browser; more code, and Reset would then clear only your own rows.
3. **Renamed column.** Pick: a short list of known other names is mapped (`promise_date` → `promised_at`) and the page says so. Any other unknown column quarantines every row of that file with the reason. The button sends one file of each kind.
4. **What the action buttons change.** Pick: they only write the log. Money figures stay as they are, and disputed and credited stay $0.00.
5. **Reset and the audit log.** Pick: Reset clears the log too, as asked. A real audit log would not be erasable.
6. **Move the app next to the database.** Pick: yes. The app runs in Virginia and the database in Singapore, so the live page takes 6 to 7 seconds per load today. One line in `vercel.json` (`"regions": ["sin1"]`). Without it a demo request would take far longer.
7. **Limits on public writes.** Pick: 5 feed batches, 50 fixes, 200 actions, 200 characters per field. Without them anyone with the link can fill the database.
8. **Bigger outcome (recommended off):** let an action on a billing overcharge mark it "disputed", so that figure becomes real in the demo. Takes a rule for which button means disputed.

## Implementation plan

The problem: the public login can only read, and the loader and rules write to fixed table names. The one idea: create temporary tables with those same names, so the unchanged code writes to the copy. Added: three demo_ tables, two small Python modules, a few endpoints and some buttons. Nothing is deleted.

### Files
| File | Change |
|---|---|
| `api/demo_schema.sql` (new) | `demo_quarantine_fixes`, `demo_feed_rows`, `demo_actions` |
| `api/demo.py` (new) | build the temporary copy, apply changes in the order made, before/after totals, save, reset |
| `api/feed.py` (new) | make a messy batch in code; map or quarantine renamed columns |
| `app.py` | POST replay, feed, action, reset; GET action log; `demo=1` on the three existing reads |
| `scripts/create_read_role.py` | create the demo_ tables, then grant |
| `api/init_db.py` | also apply `demo_schema.sql` |
| `web/src` | Live/Demo switch, buttons, fix form, before/after strip, action log tab |
| `vercel.json` | `"regions": ["sin1"]` |
| `tests/test_demo.py` (new), `tests/test_create_read_role.py` | see Tests |
| `README.md` | how the demo works |

Not touched: `api/ingest.py`, `api/parsers.py`, `api/load.py`, `api/reconcile.py`, `api/report.py`, `api/schema.sql`, and every real table.

### How one demo request works
1. Open a direct (unpooled) database connection, start a transaction and `SET LOCAL search_path TO pg_temp`. Neon's pooled connection, which the site uses elsewhere, does not support temporary tables or `SET`; the direct one is the same login with `-pooler` removed from the host.
2. Run `schema.sql` there, then copy the live rows in.
3. Apply saved feed batches and fixes, oldest first, through `load_file()`.
4. Run `reconcile()`, then read with the existing `dashboard()`.
5. Roll back. Nothing from the copy is ever committed, so it cannot linger and hide the real tables.

A change is tried on the copy first and saved to its demo_ table only if that works, so one bad input cannot break the demo for everyone. A demo exception keeps the live ID when it exists live, and otherwise gets an ID made from its order, reason and invoice, so IDs stay the same between requests.

### The three items
- **Replay.** Each quarantine row in Demo gets an edit form with its fields plus the expected ones it lacks. The row is named by its stored fingerprint (`record_hash`). The result says loaded, duplicate, or rejected again with the new reason, with at risk, value exposed, exception count and quarantined count before and after.
- **Dirty feed.** Each press makes new order, event and invoice IDs, dated around the as-of date: a good ERP file with a renamed column, an ERP file with an unknown column, a duplicate event, out-of-order events, a bad date, a non-USD invoice and an orphan. The page shows per file: read = loaded + duplicate + quarantined.
- **Actions.** The server looks up the exception and its amounts itself; the page sends only the ID and the action. One row: time, exception ID, order, reason, action, at-risk amount, value exposed.

### SQL grants for the public login
Today (checked on the live database): SELECT on `exceptions`, `orders`, `tracking_events`, `invoices`, `quarantine`; nothing on `load_batches`; no right to create in the schema; temporary tables allowed.

Added:
```sql
GRANT TEMPORARY ON DATABASE <current database> TO swiftship_read;  -- already true by default
GRANT SELECT, INSERT, DELETE ON public.demo_quarantine_fixes,
      public.demo_feed_rows, public.demo_actions TO swiftship_read;
```
No UPDATE, no TRUNCATE, nothing new on any real table. The login keeps its name, `swiftship_read`, because renaming means a new password and a Vercel change.

Proof after the build: try INSERT, UPDATE and DELETE (each touching zero rows) on all six real tables as the public login and show each refusal, plus the privilege list including TRUNCATE.

### Failures
| What fails | What the user sees |
|---|---|
| The fix is still bad | "Rejected again" with the exact reason; figures unchanged |
| Input the database cannot store (huge amount, odd characters) | 422 naming the problem; nothing saved |
| The row was already fixed or reset by someone else | "No longer in quarantine, reload" |
| A limit is reached | "Demo is full, press Reset demo" |
| Exception ID not found | 404, reload |
| Database unreachable or demo_ tables missing | 503, no error detail |

### Tests
In a throwaway schema, like the existing tests:
- A replay changes the figures and drops the quarantined count by one; a still-bad fix changes nothing.
- A known renamed column loads; an unknown one quarantines every row with the reason; read = loaded + duplicate + quarantined.
- Replay, feed, action and reset leave every real table identical, row for row.
- On the live database, as the public login: writes to real tables are refused (skipped without `.env.vercel`).
- An action writes exactly one row with the server's amount; reset empties only demo_ tables.
- After a demo request the same connection still reads live figures.
- The limits hold; the frontend still does no money math.

### Steps
1. Demo tables, `api/demo.py`, tests for replay.
2. `api/feed.py` and its tests.
3. Actions, reset, grant script and its tests.
4. Frontend; check in a headless browser at wide and phone widths.
5. `/review`, fix what it proves, ask you about design choices.
6. `pytest`, paste the full output.
7. Run the grant script on the live database, commit "Add three stretch items: replay, dirty feed and audit log", push, redeploy, time the live page, open it in a private window.

### Prior art & build-vs-reuse

**Q1. What already exists?** Here: `load_file()`, `reconcile()`, `dashboard()`, `usd()`, the grant script, the throwaway-schema test fixture. Outside: Postgres temporary tables, Neon database branches, Vercel function regions.

**Q2. Candidates**
| Candidate | Verdict | License | Upkeep | Security and operational fit |
|---|---|---|---|---|
| `load_file`, `reconcile`, `dashboard` | reuse | own code | current | tried on temporary tables under the public login |
| Postgres temporary tables | reuse | built in | current | no new access; gone on rollback |
| Neon branch per demo | skip | hosted | current | needs an admin API key inside a public app |
| Permanent demo copies of all tables | skip | own code | - | needs create rights or duplicated code |

**Q3. Strongest evidence against.** Rebuilding the copy on every demo request repeats work, and it leans on search-path order: if that order were wrong, the code would aim at real tables. The database refuses those writes for the public login, and the tests compare the real tables before and after.

**Q4. What the research changed**
| Decision | Changed (yes/no) | Origin | Note |
|---|---|---|---|
| Use temporary tables | no | internal peer/code audit | Unchanged (justified): the spike under the public login worked |
| Roll back instead of commit | no | external primary source | Unchanged (justified): Postgres keeps temporary tables until the session ends, so dropping them is needed |
| Direct connection for demo requests | yes | external primary source | Neon lists temporary tables and SET as unsupported on pooled connections |
| Pin the region | yes | internal peer/code audit | measured 6 to 7 s; app in iad1, database in ap-southeast-1 |

External decision shifts: 1

**Q5. Where I stopped.** 1 pass. Calls: 0 searches, 0 failed, 5 documentation pages read, plus a code read, a privilege check, two rolled-back spikes on the live database and a timing of the live page. Sources that changed a decision: 1 (Neon pooling). Sources that only confirmed one: Postgres search path and CREATE TABLE, Vercel regions.
Invariance check: would another pass flip a disposition, license constraint or architectural fork? no, because the mechanism was run, not only read about.

| Candidate | Kind | Claim Status | URL | HTTP | Cited As Spec | API Fields |
|---|---|---|---|---|---|---|
| Postgres search_path | spec_or_doc | verified_live | https://www.postgresql.org/docs/current/runtime-config-client.html | 200 | yes | - |
| Postgres CREATE TABLE | spec_or_doc | verified_live | https://www.postgresql.org/docs/current/sql-createtable.html | 200 | yes | - |
| Neon connection pooling | spec_or_doc | verified_live | https://neon.com/docs/connect/connection-pooling | 200 | yes | - |
| Vercel function region | spec_or_doc | verified_live | https://vercel.com/docs/functions/configuring-functions/region | 200 | yes | - |
| Vercel region list | spec_or_doc | verified_live | https://vercel.com/docs/regions | 200 | yes | - |

### Alternatives
- **Keep the pooled connection for demo requests:** it worked in a test inside one transaction, but Neon's docs do not promise it.
- **Permanent demo copies of the tables:** faster reads, more tables, wider rights or copied code.
- **Run only the rules in memory, skip the loader:** simpler, but the request says the same loader.
- **Neon branch:** true isolation, but an admin key in the app.

### Trade-offs
- Every demo request rebuilds the copy. Fine at a few hundred rows; it would not be at millions.
- One shared demo: a visitor can see, and reset, what another did.
- The live loader still ignores unknown columns: a renamed `carrier` or `contracted_rate` column would load as blank with no warning. The demo feed catches it; the live loader is left alone as asked.

### What can't be undone
Anyone with the link can type text into a demo field, and others see it until Reset. The public login gains write access to the three demo_ tables only, which can be revoked. No real table changes.

### What's still uncertain
- How fast a demo request is in Singapore. Measured after deploy.
- Whether `README.md` (the as-of date and penalty rates) is present inside the deployed function, which `reconcile()` reads. Checked right after deploy.

## Review record
