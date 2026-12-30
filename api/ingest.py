"""Load one file into the database, safely.

Two layers:
  1. classify(): pure Python. For every row decides: insert, duplicate, or quarantine.
  2. load_file(): talks to Postgres. One transaction per file, so a crash loads nothing.

Rules (also in data/seed_manifest.json):
  - same id + same content as a loaded row  -> duplicate (counted, not inserted)
  - same id + different content             -> quarantined as conflicting_duplicate (first wins)
  - cannot be parsed                        -> quarantined with the exact reason
  - orphans (no matching ERP order)         -> loaded as normal, Part B raises them
Every row read ends up in exactly one of: inserted, duplicate, quarantined.
"""
import csv
import hashlib
import json
from pathlib import Path
from typing import Callable, NamedTuple

from psycopg.types.json import Jsonb

from api.parsers import (ParseError, parse_carrier, parse_event_status, parse_id, parse_invoice_kind,
                         parse_money, parse_order_status, parse_tier, parse_timestamp)


def _f(name, fn, *args):
    """Run a parser and put the field name in the error text."""
    try:
        return fn(*args)
    except ParseError as e:
        raise ParseError(e.code, f"{name}: {e.detail}") from None


# ---------- one prepare function per source: raw row -> clean row (or ParseError) ----------

def prepare_erp(raw):
    order_value = _f("order_value", parse_money, raw.get("order_value"))
    contracted = raw.get("contracted_rate")
    blank = contracted is None or str(contracted).strip() == ""
    return {
        "order_id": _f("order_id", parse_id, raw.get("order_id")),
        "promised_at": _f("promised_at", parse_timestamp, raw.get("promised_at")),
        "order_value_cents": order_value.usd_cents,
        "contracted_rate_cents": None if blank else _f("contracted_rate", parse_money, contracted).usd_cents,
        "tier": _f("customer_tier", parse_tier, raw.get("customer_tier")),
        "carrier": parse_carrier(raw.get("carrier")),
        "status": _f("status", parse_order_status, raw.get("status")),
        "raw_promised_at": str(raw.get("promised_at")),
    }


def prepare_tracking(raw):
    return {
        "event_id": _f("event_id", parse_id, raw.get("event_id")),
        "order_id": _f("order_id", parse_id, raw.get("order_id"), "missing_order_id"),
        "status": _f("status", parse_event_status, raw.get("status")),
        "event_ts": _f("timestamp", parse_timestamp, raw.get("timestamp")),
        "raw_event_ts": str(raw.get("timestamp")),
    }


def prepare_invoice(raw):
    money = _f("amount", parse_money, raw.get("amount"))
    return {
        "invoice_id": _f("invoice_id", parse_id, raw.get("invoice_id")),
        "order_id": _f("order_id", parse_id, raw.get("order_id"), "missing_order_id"),
        "carrier": parse_carrier(raw.get("carrier")),
        "kind": _f("type", parse_invoice_kind, raw.get("type")),
        "amount_cents": money.usd_cents,
        "currency": money.currency,
        "original_amount_raw": str(raw.get("amount")),
        "invoiced_at": _f("invoice_date", parse_timestamp, raw.get("invoice_date")),
    }


class Source(NamedTuple):
    table: str
    key: str
    prepare: Callable
    compare: list   # fields that decide "same content". Raw text is not compared.
    columns: list   # columns to insert


SOURCES = {
    "erp": Source("orders", "order_id", prepare_erp,
                  ["promised_at", "order_value_cents", "contracted_rate_cents", "tier", "carrier", "status"],
                  ["order_id", "promised_at", "order_value_cents", "contracted_rate_cents", "tier",
                   "carrier", "status", "raw_promised_at"]),
    "tracking": Source("tracking_events", "event_id", prepare_tracking,
                       ["order_id", "status", "event_ts"],
                       ["event_id", "order_id", "status", "event_ts", "raw_event_ts"]),
    "invoice": Source("invoices", "invoice_id", prepare_invoice,
                      ["order_id", "carrier", "kind", "amount_cents", "currency", "invoiced_at"],
                      ["invoice_id", "order_id", "carrier", "kind", "amount_cents", "currency",
                       "original_amount_raw", "invoiced_at"]),
}


# ---------- layer 1: decide what happens to each row (no database) ----------

class Result(NamedTuple):
    inserts: list       # clean rows to insert
    duplicates: int
    quarantined: list   # (raw_row, reason)


def classify(rows, source: Source, existing: dict) -> Result:
    """`existing` maps key -> tuple of compare fields, for rows already in the database."""
    seen = dict(existing)
    inserts, duplicates, quarantined = [], 0, []
    for raw in rows:
        try:
            if not isinstance(raw, dict):
                raise ParseError("bad_record", f"expected an object with fields, got {raw!r}")
            clean = source.prepare(raw)
        except ParseError as e:
            quarantined.append((raw, str(e)))
            continue
        key = clean[source.key]
        content = tuple(clean[f] for f in source.compare)
        if key not in seen:
            seen[key] = content
            inserts.append(clean)
        elif seen[key] == content:
            duplicates += 1
        else:
            quarantined.append((raw, f"conflicting_duplicate: {source.key} {key!r} "
                                     f"was already loaded with different content"))
    return Result(inserts, duplicates, quarantined)


# ---------- reading files ----------

def read_rows(path: Path):
    """CSV or JSON list. A file that cannot be read at all raises, loading nothing."""
    if path.suffix.lower() == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: expected a JSON list of records")
    return data


def record_hash(raw) -> str:
    return hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode()).hexdigest()


# ---------- layer 2: the database ----------

def load_file(conn, source_name: str, path: Path) -> dict:
    """Load one file in one transaction. Returns the counts that were also saved in load_batches."""
    source = SOURCES[source_name]
    rows = read_rows(path)
    with conn.transaction():
        # Existing rows, so a re-run sees them as duplicates. Fine at this size.
        cols = ", ".join([source.key] + source.compare)
        existing = {r[0]: tuple(r[1:]) for r in conn.execute(f"SELECT {cols} FROM {source.table}")}
        result = classify(rows, source, existing)

        batch_id = conn.execute(
            "INSERT INTO load_batches (source, file_name, rows_read, rows_inserted, rows_duplicate, rows_quarantined) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING batch_id",
            (source_name, path.name, len(rows), len(result.inserts), result.duplicates, len(result.quarantined)),
        ).fetchone()[0]

        names = ", ".join(source.columns + ["batch_id"])
        marks = ", ".join(["%s"] * (len(source.columns) + 1))
        sql = f"INSERT INTO {source.table} ({names}) VALUES ({marks}) ON CONFLICT ({source.key}) DO NOTHING"
        inserted = 0
        for clean in result.inserts:  # file order is kept, so seq records arrival order
            inserted += conn.execute(sql, [clean[c] for c in source.columns] + [batch_id]).rowcount
        if inserted != len(result.inserts):
            raise RuntimeError(f"{path.name}: planned {len(result.inserts)} inserts, database took {inserted}")

        for raw, reason in result.quarantined:
            conn.execute(
                "INSERT INTO quarantine (source, raw_record, reason, record_hash, batch_id) "
                "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (source, record_hash) DO NOTHING",
                (source_name, Jsonb(raw, dumps=lambda o: json.dumps(o, default=str)), reason, record_hash(raw), batch_id),
            )
    return {"source": source_name, "file": path.name, "rows_read": len(rows),
            "inserted": len(result.inserts), "duplicate": result.duplicates,
            "quarantined": len(result.quarantined)}
