"""End-to-end loader tests against a real Postgres. Skipped when DATABASE_URL is not set.

Each run makes its own throwaway schema and drops it afterwards, so the tests never touch
real tables in the database.
"""
import json
import os
import uuid
from pathlib import Path

import pytest

from api.db import get_connection
from api.ingest import load_file
from api.load import FILES

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not Path(".env").exists(),
                                reason="DATABASE_URL is not set")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MANIFEST = json.loads((DATA / "seed_manifest.json").read_text())
SCHEMA_SQL = (ROOT / "api" / "schema.sql").read_text()
SOURCE_OF_TABLE = {"orders": "erp", "tracking_events": "tracking", "invoices": "invoice"}


@pytest.fixture()
def conn():
    name = "t_" + uuid.uuid4().hex[:10]
    c = get_connection()
    c.autocommit = True
    c.execute(f"CREATE SCHEMA {name}")
    c.execute(f"SET search_path TO {name}")
    c.execute(SCHEMA_SQL)
    yield c
    c.execute(f"DROP SCHEMA {name} CASCADE")
    c.close()


def load_everything(conn):
    return [load_file(conn, source, DATA / name) for source, name in FILES]


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def table_counts(conn):
    return {t: count(conn, t) for t in ["orders", "tracking_events", "invoices", "quarantine", "load_batches"]}


def test_first_load_matches_the_manifest(conn):
    reports = load_everything(conn)
    for source in ["erp", "tracking", "invoice"]:
        mine = [r for r in reports if r["source"] == source]
        want = MANIFEST["expected"][source]
        assert sum(r["rows_read"] for r in mine) == want["rows_read"]
        assert sum(r["inserted"] for r in mine) == want["inserted"]
        assert sum(r["duplicate"] for r in mine) == want["duplicate"]
        assert sum(r["quarantined"] for r in mine) == want["quarantined"]
    assert count(conn, "orders") == MANIFEST["expected"]["erp"]["inserted"]
    assert count(conn, "tracking_events") == MANIFEST["expected"]["tracking"]["inserted"]
    assert count(conn, "invoices") == MANIFEST["expected"]["invoice"]["inserted"]
    assert count(conn, "quarantine") == len(MANIFEST["quarantine"])


def test_loading_twice_adds_nothing(conn):
    load_everything(conn)
    before = table_counts(conn)
    second = load_everything(conn)
    after = table_counts(conn)
    assert all(r["inserted"] == 0 for r in second)
    assert {k: v for k, v in after.items() if k != "load_batches"} == \
           {k: v for k, v in before.items() if k != "load_batches"}
    assert after["load_batches"] == 2 * before["load_batches"]   # each load is logged


def test_every_row_is_accounted_for(conn):
    load_everything(conn)
    load_everything(conn)
    rows = conn.execute("SELECT rows_read, rows_inserted, rows_duplicate, rows_quarantined FROM load_batches").fetchall()
    assert rows and all(r[0] == r[1] + r[2] + r[3] for r in rows)


def test_quarantine_has_exact_reasons(conn):
    load_everything(conn)
    reasons = conn.execute("SELECT source, reason FROM quarantine").fetchall()
    got = sorted((s, r.split(":")[0]) for s, r in reasons)
    want = sorted((q["source"], q["reason_code"]) for q in MANIFEST["quarantine"])
    assert got == want
    assert all(len(r) > len(r.split(":")[0]) + 2 for _, r in reasons)   # has a detail, not just a code


def test_conflicting_duplicate_keeps_first_row(conn):
    load_everything(conn)
    order_id = next(q["id"] for q in MANIFEST["quarantine"]
                    if q["source"] == "erp" and q["reason_code"] == "conflicting_duplicate")
    value = conn.execute("SELECT order_value_cents FROM orders WHERE order_id = %s", (order_id,)).fetchone()[0]
    assert value != 9999900


def test_orphans_are_loaded_not_dropped(conn):
    load_everything(conn)
    orphan_events = conn.execute(
        "SELECT count(*) FROM tracking_events t WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.order_id = t.order_id)"
    ).fetchone()[0]
    orphan_invoices = conn.execute(
        "SELECT count(*) FROM invoices i WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.order_id = i.order_id)"
    ).fetchone()[0]
    assert orphan_events == len(MANIFEST["faults"]["orphan_event_orders"])
    assert orphan_invoices == len(MANIFEST["faults"]["orphan_invoice_orders"])


def test_missing_carriers_are_null_and_out_of_order_is_kept(conn):
    load_everything(conn)
    assert count(conn, "orders WHERE carrier IS NULL") == len(MANIFEST["faults"]["missing_carrier_orders"])
    # arrival order (seq) disagrees with event time for some orders
    out_of_order = conn.execute(
        "SELECT count(DISTINCT a.order_id) FROM tracking_events a JOIN tracking_events b "
        "ON a.order_id = b.order_id AND a.seq < b.seq AND a.event_ts > b.event_ts"
    ).fetchone()[0]
    assert out_of_order == MANIFEST["faults"]["orders_with_out_of_order_events"]


def test_money_is_whole_cents_in_usd(conn):
    load_everything(conn)
    # EUR 110.20 -> 12122 cents at the fixed rate; check one real converted invoice exists
    row = conn.execute("SELECT count(*) FROM invoices WHERE currency <> 'USD'").fetchone()[0]
    assert row > 0
    assert conn.execute("SELECT pg_typeof(amount_cents)::text FROM invoices LIMIT 1").fetchone()[0] == "bigint"


def test_unreadable_file_loads_nothing(conn, tmp_path):
    bad = tmp_path / "tracking_events.json"
    bad.write_text('{"not": "a list"}')
    with pytest.raises(ValueError):
        load_file(conn, "tracking", bad)
    assert table_counts(conn) == {"orders": 0, "tracking_events": 0, "invoices": 0,
                                  "quarantine": 0, "load_batches": 0}
