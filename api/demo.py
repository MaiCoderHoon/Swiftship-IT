"""The demo buttons: fix and replay, dirty feed, audit log, reset.

The real tables are never written. A change is saved in a demo_ table; to show what it does,
scratch() builds a temporary copy of the data, applies every saved change to it with the
unchanged loader and rules, and throws the copy away.

Every function here needs a DIRECT database connection (api.db.get_direct_connection):
temporary tables and SET are not supported on Neon's pooled connection.
"""
import csv
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path

from psycopg import sql
from psycopg.types.json import Jsonb

from api import dashboard as D
from api.feed import COLUMNS, adapt, make_batch
from api.ingest import load_file, record_hash
from api.reconcile import reconcile
from api.report import usd

# Anyone with the link can press these buttons, so each one stops somewhere.
MAX_BATCHES = 5
MAX_FIXES = 50
MAX_ACTIONS = 200
MAX_FIELD_CHARS = 200
ACTIONS = ("approve", "resolve", "escalate")
NEW_ID_BASE = 10_000_000_000  # ids for exceptions that exist only in the demo copy

SCHEMA_SQL = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
# Real table -> the columns copied into the temporary one. batch_id is left out.
COPIED = {
    "orders": "order_id, promised_at, order_value_cents, contracted_rate_cents, tier, carrier, status, raw_promised_at",
    "tracking_events": "event_id, order_id, status, event_ts, raw_event_ts",
    "invoices": "invoice_id, order_id, carrier, kind, amount_cents, currency, original_amount_raw, invoiced_at",
    "quarantine": "quarantine_id, source, raw_record, reason, record_hash, quarantined_at",
}


class DemoError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message
        super().__init__(message)


def totals(conn):
    """The four figures shown before and after a change. Summed in SQL."""
    at_risk, exposed, rows = conn.execute(
        "SELECT coalesce(sum(counted_cents),0), coalesce(sum(exposure_cents),0), count(*) FROM exceptions").fetchone()
    quarantined = conn.execute("SELECT count(*) FROM quarantine").fetchone()[0]
    return {"at_risk": usd(at_risk), "value_exposed": usd(exposed), "exceptions": rows, "quarantined": quarantined}


# ---------- the temporary copy ----------

@contextmanager
def scratch(conn):
    """Temporary tables holding the real rows plus every saved demo change. Inside the block,
    unqualified table names mean the copy. Everything is rolled back on the way out."""
    real = sql.Identifier(conn.execute("SELECT current_schema()").fetchone()[0])
    with conn.transaction(force_rollback=True):
        conn.execute("SET LOCAL search_path TO pg_temp")  # the real tables are now out of reach by name
        conn.execute(SCHEMA_SQL)                          # so every table is created as a temporary one
        for table, columns in COPIED.items():
            conn.execute(sql.SQL("INSERT INTO pg_temp.{t} ({c}) {o} SELECT {c} FROM {real}.{t} ORDER BY {by}").format(
                t=sql.Identifier(table), c=sql.SQL(columns), real=real,
                o=sql.SQL("OVERRIDING SYSTEM VALUE" if table == "quarantine" else ""),
                by=sql.SQL("seq" if table == "tracking_events" else "1")))  # seq keeps arrival order
        # New rejects must not collide with the ids just copied.
        conn.execute("ALTER TABLE pg_temp.quarantine ALTER quarantine_id RESTART WITH 1000000")
        applied = _apply_changes(conn, real)
        reconcile(conn)
        _keep_ids_stable(conn, real)
        yield applied


def _apply_changes(conn, real):
    """Saved feed batches and fixes, oldest first, through the real loader."""
    batches = {}  # batch_no -> (made_at, {(source, file_name): rows})
    for batch_no, made_at, source, file_name, raw in conn.execute(sql.SQL(
            "SELECT batch_no, made_at, source, file_name, raw_record FROM {}.demo_feed_rows ORDER BY row_id"
    ).format(real)).fetchall():
        batches.setdefault(batch_no, (made_at, {}))[1].setdefault((source, file_name), []).append(raw)
    fixes = conn.execute(sql.SQL(
        "SELECT fix_id, made_at, source, record_hash, fixed_record FROM {}.demo_quarantine_fixes ORDER BY fix_id"
    ).format(real)).fetchall()

    steps = [(made_at, "batch", (batch_no, files)) for batch_no, (made_at, files) in batches.items()]
    steps += [(f[1], "fix", f) for f in fixes]
    applied = {"files": [], "fixes": {}}
    with tempfile.TemporaryDirectory() as folder:
        for _, kind, step in sorted(steps, key=lambda s: s[0]):
            if kind == "batch":
                batch_no, files = step
                for (source, file_name), rows in files.items():
                    applied["files"].append({"batch": batch_no, **_load_feed_file(conn, folder, source, file_name, rows)})
            else:
                fix_id, _, source, old_hash, fixed = step
                applied["fixes"][fix_id] = _replay(conn, folder, fix_id, source, old_hash, fixed)
    return applied


def _write(folder, file_name, rows):
    """Back into a real file, so the loader reads it exactly as it reads any other."""
    path = Path(folder) / file_name
    if path.suffix == ".csv":
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            writer.writeheader()
            writer.writerows(rows)
    else:
        path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def _load_feed_file(conn, folder, source, file_name, rows):
    rows_to_load, note, problem = adapt(source, rows)
    if problem is None:
        result = load_file(conn, source, _write(folder, file_name, rows_to_load))
        return {**result, "note": note}
    # The columns cannot be trusted: quarantine every row, and count them like the loader does.
    reason = f"bad_columns: {problem}"
    batch_id = conn.execute(
        "INSERT INTO load_batches (source, file_name, rows_read, rows_inserted, rows_duplicate, rows_quarantined)"
        " VALUES (%s, %s, %s, 0, 0, %s) RETURNING batch_id", (source, file_name, len(rows), len(rows))).fetchone()[0]
    for raw in rows:
        conn.execute("INSERT INTO quarantine (source, raw_record, reason, record_hash, batch_id)"
                     " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (source, record_hash) DO NOTHING",
                     (source, Jsonb(raw), reason, record_hash(raw), batch_id))
    return {"source": source, "file": file_name, "rows_read": len(rows), "inserted": 0, "duplicate": 0,
            "quarantined": len(rows), "note": reason}


def _replay(conn, folder, fix_id, source, old_hash, fixed):
    """Take one row out of the copy's quarantine and load the edited version."""
    gone = conn.execute("DELETE FROM quarantine WHERE source = %s AND record_hash = %s", (source, old_hash))
    if gone.rowcount == 0:
        return {"outcome": "skipped", "reason": None}
    result = load_file(conn, source, _write(folder, f"fix{fix_id}.json", [fixed]))
    if result["inserted"]:
        return {"outcome": "loaded", "reason": None}
    if result["duplicate"]:
        return {"outcome": "duplicate", "reason": None}
    reason = conn.execute("SELECT reason FROM quarantine WHERE source = %s AND record_hash = %s",
                          (source, record_hash(fixed))).fetchone()
    return {"outcome": "rejected", "reason": reason[0] if reason else None}


def _keep_ids_stable(conn, real):
    """reconcile() numbers exceptions afresh each time. Give each the id it has in the real
    table, or one made from what it is about, so an id means the same thing on every request."""
    conn.execute("ALTER TABLE pg_temp.exceptions ALTER exception_id DROP IDENTITY")
    conn.execute("UPDATE pg_temp.exceptions SET exception_id = -exception_id")  # out of the way first
    conn.execute(sql.SQL(
        "UPDATE pg_temp.exceptions e SET exception_id = coalesce("
        " (SELECT l.exception_id FROM {}.exceptions l WHERE l.reason = e.reason AND l.order_id = e.order_id"
        "  AND l.invoice_id IS NOT DISTINCT FROM e.invoice_id),"
        " %s + abs(hashtext(concat_ws('~', e.reason, e.order_id, e.invoice_id))::bigint))").format(real),
        (NEW_ID_BASE,))


# ---------- reads ----------

def dashboard_view(conn, carrier=None, tier=None, exception_type=None):
    """The same dashboard, over the copy, plus what the demo changed."""
    live = totals(conn)
    with scratch(conn) as applied:
        data = D.dashboard(conn, carrier=carrier, tier=tier, exception_type=exception_type)
        if data is None:
            return None
        data["demo"] = {"live": live, "demo": totals(conn), "files": applied["files"],
                        "fixes": len(applied["fixes"])}
    return data


def exception_view(conn, exception_id):
    with scratch(conn):
        return D.exception_detail(conn, exception_id)


def quarantine_view(conn):
    """The quarantine list, with what the edit form needs. Reads whatever the names point at:
    the real table, or the copy when called inside scratch()."""
    records = D.quarantine_list(conn)
    hashes = dict(conn.execute("SELECT quarantine_id, record_hash FROM quarantine").fetchall())
    for r in records:
        r["record_hash"] = hashes[r["id"]]
        raw = r["record"] if isinstance(r["record"], dict) else None
        r["fields"] = None if raw is None else [
            {"name": name, "value": "" if raw.get(name) is None else str(raw[name])} for name in COLUMNS[r["source"]]]
    return records


def action_log(conn):
    rows = conn.execute(
        "SELECT action_id, acted_at, exception_id, order_id, reason, invoice_id, action, amount_cents,"
        " exposure_cents, view FROM demo_actions ORDER BY action_id DESC").fetchall()
    return [{"id": r[0], "time": D._ts(r[1]), "exception_id": str(r[2]), "order_id": r[3], "reason": r[4],
             "invoice_id": r[5], "action": r[6], "amount": usd(r[7]), "value_exposed": usd(r[8]), "view": r[9]}
            for r in rows]


# ---------- writes: demo_ tables only ----------

def _lock(conn):
    """One writer at a time, so the limits hold and changes keep a clear order."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('swiftship_demo'))")


def _count(conn, what):
    queries = {"batches": "SELECT coalesce(max(batch_no),0) FROM demo_feed_rows",
               "fixes": "SELECT count(*) FROM demo_quarantine_fixes",
               "actions": "SELECT count(*) FROM demo_actions"}
    return conn.execute(queries[what]).fetchone()[0]


def _full(what, limit):
    return DemoError(429, f"The demo is full ({limit} {what}). Press Reset demo.")


def add_feed(conn):
    """One press of "Simulate dirty feed": save a new messy batch and show what it did."""
    with conn.transaction():
        _lock(conn)
        done = _count(conn, "batches")
        if done >= MAX_BATCHES:
            raise _full("feed batches", MAX_BATCHES)
        with scratch(conn):
            before = totals(conn)
        for source, file_name, rows in make_batch(done + 1):
            for raw in rows:
                conn.execute("INSERT INTO demo_feed_rows (batch_no, source, file_name, raw_record)"
                             " VALUES (%s, %s, %s, %s)", (done + 1, source, file_name, Jsonb(raw)))
        with scratch(conn) as applied:
            after = totals(conn)
            D.dashboard(conn)  # if the page could not be built from this, nothing is saved
    return {"before": before, "after": after, "files": [f for f in applied["files"] if f["batch"] == done + 1]}


def _checked_fields(source, fields):
    if source not in COLUMNS:
        raise DemoError(422, f"unknown source {source!r}")
    unknown = sorted(set(fields) - set(COLUMNS[source]))
    if unknown:
        raise DemoError(422, f"not a field of {source}: {', '.join(unknown)[:MAX_FIELD_CHARS]}")
    for name, value in fields.items():
        if len(value) > MAX_FIELD_CHARS:
            raise DemoError(422, f"{name} is longer than {MAX_FIELD_CHARS} characters")
    return fields


def add_fix(conn, source, old_hash, fields):
    """Edit one quarantined row and replay it through the loader and the rules."""
    _checked_fields(source, fields)
    with conn.transaction():
        _lock(conn)
        if _count(conn, "fixes") >= MAX_FIXES:
            raise _full("fixes", MAX_FIXES)
        with scratch(conn):
            row = conn.execute("SELECT raw_record FROM quarantine WHERE source = %s AND record_hash = %s",
                               (source, old_hash)).fetchone()
            if row is None or not isinstance(row[0], dict):
                raise DemoError(409, "That row is not in the demo's quarantine any more: it was already fixed, or the demo"
                                     " was reset. Switch to Demo to see it, or press Reset demo.")
            before = totals(conn)
        # A blank box for a field the record never had stays absent.
        fixed = {name: value for name, value in fields.items() if value.strip() or name in row[0]}
        fix_id = conn.execute(
            "INSERT INTO demo_quarantine_fixes (source, record_hash, fixed_record) VALUES (%s, %s, %s)"
            " RETURNING fix_id", (source, old_hash, Jsonb(fixed))).fetchone()[0]
        with scratch(conn) as applied:
            after = totals(conn)
            D.dashboard(conn)  # if the page could not be built from this, nothing is saved
    return {"before": before, "after": after, **applied["fixes"][fix_id]}


def add_action(conn, exception_id, action, demo):
    """One button press -> one audit row. The amounts come from the database, not the page."""
    if action not in ACTIONS:
        raise DemoError(422, f"unknown action {action!r}")
    find = ("SELECT order_id, reason, invoice_id, counted_cents, exposure_cents FROM exceptions"
            " WHERE exception_id = %s")
    with conn.transaction():
        _lock(conn)
        if _count(conn, "actions") >= MAX_ACTIONS:
            raise _full("actions", MAX_ACTIONS)
        if demo:
            with scratch(conn):
                found = conn.execute(find, (exception_id,)).fetchone()
        else:
            found = conn.execute(find, (exception_id,)).fetchone()
        if found is None:
            raise DemoError(404, "No such exception. The report may have changed; reload.")
        conn.execute(
            "INSERT INTO demo_actions (exception_id, order_id, reason, invoice_id, action, amount_cents,"
            " exposure_cents, view) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (exception_id, found[0], found[1], found[2], action, found[3], found[4], "demo" if demo else "live"))
    return {"order_id": found[0], "action": action, "amount": usd(found[3])}


def reset(conn):
    """Empty the three demo tables. Nothing else."""
    with conn.transaction():
        _lock(conn)
        conn.execute("DELETE FROM demo_feed_rows")
        conn.execute("DELETE FROM demo_quarantine_fixes")
        conn.execute("DELETE FROM demo_actions")
