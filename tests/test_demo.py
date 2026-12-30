"""Tests for the demo buttons. The database ones use a throwaway schema standing in for the
real tables, loaded once; each test starts with empty demo_ tables."""
import os
import uuid
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values
from fastapi import HTTPException

import app as web
from api import dashboard as D
from api import demo
from api.db import direct_url, get_direct_connection
from api.feed import COLUMNS, adapt, make_batch
from api.ingest import load_file
from api.load import FILES
from api.reconcile import reconcile
from api.report import usd

ROOT = Path(__file__).resolve().parent.parent
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (ROOT / ".env").exists(),
                              reason="DATABASE_URL is not set")
REAL_TABLES = ["orders", "tracking_events", "invoices", "quarantine", "exceptions", "load_batches"]


@pytest.fixture(scope="module")
def loaded():
    name = "t_" + uuid.uuid4().hex[:10]
    c = get_direct_connection()
    c.execute(f"CREATE SCHEMA {name}")
    c.execute(f"SET search_path TO {name}")
    for schema in ("schema.sql", "demo_schema.sql"):
        c.execute((ROOT / "api" / schema).read_text(encoding="utf-8"))
    for source, file_name in FILES:
        load_file(c, source, ROOT / "data" / file_name)
    reconcile(c)
    yield c, name
    c.execute(f"DROP SCHEMA {name} CASCADE")
    c.close()


@pytest.fixture()
def conn(loaded):
    demo.reset(loaded[0])
    return loaded[0]


def real_tables(conn):
    """A fingerprint of every row of every real table."""
    return {t: conn.execute(f"SELECT count(*), md5(coalesce(string_agg(x::text, '|' ORDER BY x::text), ''))"
                            f" FROM {t} x").fetchone() for t in REAL_TABLES}


def quarantined_row(conn, source, code):
    return next(r for r in demo.quarantine_view(conn) if r["source"] == source and r["reason_code"] == code)


def fields_of(row, **changes):
    return {**{f["name"]: f["value"] for f in row["fields"]}, **changes}


def at_risk_cents(conn):
    return conn.execute("SELECT sum(counted_cents) FROM exceptions").fetchone()[0]


# ---------- fix and replay ----------

@needs_db
def test_a_replay_changes_the_figures(conn):
    cents = at_risk_cents(conn)
    row = quarantined_row(conn, "erp", "bad_tier")
    got = demo.add_fix(conn, "erp", row["record_hash"], fields_of(row, customer_tier="Standard"))

    assert got["outcome"] == "loaded"
    assert got["before"]["at_risk"] == usd(cents)
    assert got["after"]["at_risk"] == usd(cents + 2500)  # 5% penalty on a $500.00 late Standard order
    assert got["after"]["exceptions"] == got["before"]["exceptions"] + 1
    assert got["after"]["quarantined"] == got["before"]["quarantined"] - 1

    shown = demo.dashboard_view(conn)
    assert shown["money"]["at_risk"] == usd(cents + 2500)
    assert shown["demo"]["live"]["at_risk"] == usd(cents)
    assert D.dashboard(conn)["money"]["at_risk"] == usd(cents)  # the real figures did not move


@needs_db
def test_a_fix_that_is_still_bad_says_why_and_changes_no_money(conn):
    row = quarantined_row(conn, "erp", "bad_tier")
    got = demo.add_fix(conn, "erp", row["record_hash"], fields_of(row, customer_tier="Gold"))
    assert got["outcome"] == "rejected"
    assert got["reason"].startswith("bad_tier:") and "Gold" in got["reason"]
    assert got["after"] == got["before"]


@needs_db
def test_fixing_a_row_that_is_gone_is_refused(conn):
    with pytest.raises(demo.DemoError) as error:
        demo.add_fix(conn, "erp", "0" * 64, {"order_id": "X"})
    assert error.value.status == 409
    assert "Reset demo" in error.value.message


@needs_db
def test_a_value_the_database_cannot_hold_is_not_saved(loaded, conn, monkeypatch):
    def connect():
        c = get_direct_connection()
        c.execute(f"SET search_path TO {loaded[1]}")
        return c

    monkeypatch.setattr(web, "get_direct_connection", connect)
    row = quarantined_row(conn, "erp", "bad_amount")
    press = web.Fix(source="erp", record_hash=row["record_hash"], fields=fields_of(row, order_value="9" * 40))
    with pytest.raises(HTTPException) as error:
        web.api_demo_fix(press)
    assert error.value.status_code == 422
    assert conn.execute("SELECT count(*) FROM demo_quarantine_fixes").fetchone()[0] == 0


def test_only_the_source_s_own_fields_of_a_limited_size_are_accepted():
    for fields in ({"drop_table": "x"}, {"order_id": "x" * (demo.MAX_FIELD_CHARS + 1)}):
        with pytest.raises(demo.DemoError) as error:
            demo._checked_fields("erp", fields)
        assert error.value.status == 422


# ---------- the dirty feed ----------

def test_a_known_renamed_column_is_mapped_and_reported():
    rows, note, problem = adapt("erp", [dict.fromkeys(COLUMNS["erp"][:1] + ["promise_date"] + COLUMNS["erp"][2:], "v")])
    assert problem is None
    assert "promised_at" in rows[0] and "promise_date" not in rows[0]
    assert "promise_date" in note and "promised_at" in note


def test_an_unknown_or_missing_column_stops_the_file():
    # carrier renamed: the loader alone would load it as blank without a word
    row = dict.fromkeys([c for c in COLUMNS["erp"] if c != "carrier"] + ["shipper"], "v")
    problem = adapt("erp", [row])[2]
    assert "unknown column 'shipper'" in problem and "missing column 'carrier'" in problem


def test_both_names_at_once_stops_the_file():
    row = dict.fromkeys(COLUMNS["erp"] + ["promise_date"], "v")
    assert "both" in adapt("erp", [row])[2]


def test_each_batch_is_repeatable_and_uses_new_ids():
    assert make_batch(1) == make_batch(1)
    ids = [{str(v) for _, _, rows in make_batch(n) for r in rows for k, v in r.items() if k.endswith("_id")}
           for n in (1, 2)]
    assert not ids[0] & ids[1]


@needs_db
def test_a_dirty_batch_is_loaded_or_quarantined_row_by_row(conn):
    got = demo.add_feed(conn)
    files = {f["file"]: f for f in got["files"]}
    assert all(f["rows_read"] == f["inserted"] + f["duplicate"] + f["quarantined"] for f in files.values())

    renamed = files["feed1_erp_renamed.csv"]
    assert (renamed["inserted"], renamed["quarantined"]) == (3, 1)  # the one is the impossible date
    assert "promise_date" in renamed["note"]
    unknown = files["feed1_erp_unknown.csv"]
    assert (unknown["inserted"], unknown["quarantined"]) == (0, 2)
    assert "deliver_by" in unknown["note"]
    assert (files["feed1_tracking.json"]["duplicate"], files["feed1_tracking.json"]["quarantined"]) == (1, 1)
    assert files["feed1_invoices.csv"]["quarantined"] == 1
    assert got["after"]["quarantined"] == got["before"]["quarantined"] + 5
    assert got["after"]["at_risk"] != got["before"]["at_risk"]

    with demo.scratch(conn):
        reasons = [r["reason"] for r in demo.quarantine_view(conn)]
        found = {r[0] for r in conn.execute("SELECT reason FROM exceptions WHERE order_id LIKE 'ORD-F1%'")}
    assert sum(r.startswith("bad_columns:") and "deliver_by" in r for r in reasons) == 2
    assert found == {"late_undelivered", "late_delivered", "no_update_48h", "above_contract", "billed_twice",
                     "orphan_invoice", "orphan_tracking"}


# ---------- actions ----------

@needs_db
def test_an_action_writes_one_row_with_the_amount_from_the_database(conn):
    top = D.dashboard(conn)["queue"][0]
    demo.add_action(conn, top["id"], "escalate", demo=False)
    rows = conn.execute("SELECT acted_at, exception_id, action, amount_cents FROM demo_actions").fetchall()
    assert len(rows) == 1
    counted = conn.execute("SELECT counted_cents FROM exceptions WHERE exception_id = %s", (top["id"],)).fetchone()[0]
    assert rows[0][0] is not None and rows[0][1:] == (top["id"], "escalate", counted)
    assert demo.action_log(conn)[0]["amount"] == usd(counted) == top["at_risk"]


@needs_db
def test_an_action_on_a_demo_only_exception_is_logged(conn):
    row = quarantined_row(conn, "erp", "bad_tier")
    demo.add_fix(conn, "erp", row["record_hash"], fields_of(row, customer_tier="Standard"))
    new = next(r for r in demo.dashboard_view(conn)["queue"] if r["order_id"] == row["record"]["order_id"])
    assert new["id"] >= demo.NEW_ID_BASE
    assert demo.exception_view(conn, new["id"])["order_id"] == new["order_id"]  # the id holds across requests
    assert demo.add_action(conn, new["id"], "approve", demo=True)["amount"] == new["at_risk"]


@needs_db
def test_an_action_on_nothing_writes_nothing(conn):
    with pytest.raises(demo.DemoError) as error:
        demo.add_action(conn, 10 ** 15, "resolve", demo=False)
    assert error.value.status == 404
    assert demo.action_log(conn) == []


# ---------- safety ----------

@needs_db
def test_the_copy_matches_the_real_data_and_leaves_nothing_behind(conn):
    real = D.dashboard(conn)
    shown = demo.dashboard_view(conn)
    assert shown["queue"] == real["queue"]  # same rows, same ids, same money
    assert shown["money"] == real["money"] and shown["kpis"] == real["kpis"]
    assert conn.execute("SELECT to_regclass('pg_temp.orders')").fetchone()[0] is None


@needs_db
def test_no_demo_button_writes_a_real_table(conn):
    before = real_tables(conn)
    top = D.dashboard(conn)["queue"][0]
    row = quarantined_row(conn, "erp", "bad_tier")
    demo.add_feed(conn)
    demo.add_fix(conn, "erp", row["record_hash"], fields_of(row, customer_tier="Standard"))
    demo.add_action(conn, top["id"], "approve", demo=False)
    demo.add_action(conn, top["id"], "resolve", demo=True)
    assert real_tables(conn) == before
    demo.reset(conn)
    assert real_tables(conn) == before
    for table in ("demo_feed_rows", "demo_quarantine_fixes", "demo_actions"):
        assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


@needs_db
def test_each_limit_holds(conn, monkeypatch):
    monkeypatch.setattr(demo, "MAX_BATCHES", 0)
    monkeypatch.setattr(demo, "MAX_FIXES", 0)
    monkeypatch.setattr(demo, "MAX_ACTIONS", 1)
    top = D.dashboard(conn)["queue"][0]
    demo.add_action(conn, top["id"], "approve", demo=False)
    for press in (lambda: demo.add_feed(conn),
                  lambda: demo.add_fix(conn, "erp", "0" * 64, {"order_id": "X"}),
                  lambda: demo.add_action(conn, top["id"], "approve", demo=False)):
        with pytest.raises(demo.DemoError) as error:
            press()
        assert error.value.status == 429


@pytest.mark.skipif(not (ROOT / ".env.vercel").exists(), reason="no public login saved in .env.vercel")
def test_the_public_login_cannot_write_a_real_table():
    """Against the live database, as the public login. Every statement touches zero rows and
    is rolled back, so it changes nothing even if it were allowed."""
    url = direct_url(dotenv_values(ROOT / ".env.vercel")["DATABASE_URL"])
    first_column = {"orders": "order_id", "tracking_events": "event_id", "invoices": "invoice_id",
                    "quarantine": "source", "exceptions": "reason", "load_batches": "source"}
    with psycopg.connect(url, connect_timeout=10) as c:
        assert c.execute("SELECT current_user").fetchone()[0] == "swiftship_read"
        for table, column in first_column.items():
            for statement in (f"INSERT INTO public.{table} ({column}) SELECT NULL::text WHERE false",
                              f"UPDATE public.{table} SET {column} = {column} WHERE false",
                              f"DELETE FROM public.{table} WHERE false"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
                    c.execute(statement)
            assert not c.execute("SELECT has_table_privilege(%s, 'TRUNCATE')", (f"public.{table}",)).fetchone()[0]
        for table in ("demo_feed_rows", "demo_quarantine_fixes", "demo_actions"):
            allowed = [p for p in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE") if c.execute(
                "SELECT has_table_privilege(%s, %s)", (f"public.{table}", p)).fetchone()[0]]
            assert allowed == ["SELECT", "INSERT", "DELETE"]
        c.rollback()
