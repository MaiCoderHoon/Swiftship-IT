"""Tests for the dashboard data layer. The database ones use a throwaway schema, like
test_app and test_loader_db. The money checks hold the dashboard equal to api.report, so
there is one source of truth for every dollar figure.
"""
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from api import dashboard as D
from api.db import get_direct_connection
from api.ingest import load_file
from api.load import FILES
from api.reconcile import reconcile
from api.report import FIX_TEXT, build_report, usd

ROOT = Path(__file__).resolve().parent.parent
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (ROOT / ".env").exists(),
                              reason="DATABASE_URL is not set")


@pytest.fixture(scope="module")
def conn():
    """A throwaway schema with the seed data loaded and reconciled. Loaded once for the whole
    module: every test here only reads, so there is nothing to isolate between them, and one
    load over the network instead of one per test keeps the suite fast."""
    name = "t_" + uuid.uuid4().hex[:10]
    c = get_direct_connection()
    c.execute(f"CREATE SCHEMA {name}")
    c.execute(f"SET search_path TO {name}")
    c.execute((ROOT / "api" / "schema.sql").read_text())
    for source, nm in FILES:
        load_file(c, source, ROOT / "data" / nm)
    reconcile(c)
    yield c
    c.execute(f"DROP SCHEMA {name} CASCADE")
    c.close()


# ---------- money matches the report (one source of truth) ----------

@needs_db
def test_unfiltered_totals_match_the_report(conn):
    d = D.dashboard(conn)
    _by_type, _by_carrier, top3, total = build_report(conn)
    assert d["money"]["at_risk"] == usd(total[1])
    assert d["money"]["value_exposed"] == usd(total[0])
    assert d["kpis"]["at_risk"] == usd(total[1])
    assert [f["label"] for f in d["flow"]["fixes"]] == [FIX_TEXT[r[1]] for r in top3]
    assert [f["at_risk"] for f in d["flow"]["fixes"]] == [usd(r[3]) for r in top3]


@needs_db
def test_disputed_and_credited_are_zero(conn):
    d = D.dashboard(conn)
    assert d["money"]["disputed"] == usd(0)
    assert d["money"]["credited"] == usd(0)


@needs_db
def test_carrier_totals_match_sql_and_follow_the_filters(conn):
    for tier, typ in ((None, None), ("Enterprise", None), (None, "billing_overcharge")):
        rows = D.dashboard(conn, tier=tier, exception_type=typ)["by_carrier"]
        where, params = D._exc_where(None, tier, typ)
        direct = dict(conn.execute(
            "SELECT carrier, sum(counted_cents) FROM exceptions" + where + " GROUP BY carrier", params).fetchall())
        assert {r["carrier"]: r["at_risk"] for r in rows} == {c: usd(v) for c, v in direct.items()}, (tier, typ)
    one = D.dashboard(conn, carrier="FFX")
    assert [(r["carrier"], r["at_risk"]) for r in one["by_carrier"]] == [("FFX", one["money"]["at_risk"])]


@needs_db
def test_every_filter_matches_a_direct_sql_sum(conn):
    for carrier in (None, "FFX", "Unassigned"):
        for tier in (None, "Enterprise", "Standard"):
            for typ in (None, "sla_breach", "billing_overcharge", "orphan_conflict"):
                d = D.dashboard(conn, carrier=carrier, tier=tier, exception_type=typ)
                where, params = D._exc_where(carrier, tier, typ)
                cents = conn.execute(
                    "SELECT coalesce(sum(counted_cents),0) FROM exceptions" + where, params).fetchone()[0]
                rows = conn.execute("SELECT count(*) FROM exceptions" + where, params).fetchone()[0]
                assert d["money"]["at_risk"] == usd(cents), (carrier, tier, typ)
                assert len(d["queue"]) == rows, (carrier, tier, typ)


@needs_db
def test_overcharges_kpi_ignores_the_type_filter(conn):
    """Overcharges respond to carrier and tier only, not to the exception-type filter."""
    base = D.dashboard(conn, exception_type="sla_breach")["kpis"]["overcharges"]
    full = D.dashboard(conn)["kpis"]["overcharges"]
    assert base == full  # the overcharge KPI did not shrink to the SLA filter


@needs_db
def test_quarantined_count_never_moves_with_filters(conn):
    total = D.dashboard(conn)["kpis"]["quarantined"]
    filtered = D.dashboard(conn, carrier="FFX", tier="Enterprise", exception_type="sla_breach")
    assert filtered["kpis"]["quarantined"] == total == 16


# ---------- breach rate ----------

@needs_db
def test_breach_rate_counts_late_over_due(conn):
    b = D.breach_rate(conn)
    assert (b["late"], b["due"]) == (13, 41)
    assert b["rate"] == "31.7%"
    # the two tiers partition the whole
    assert b["by_tier"]["Enterprise"]["due"] + b["by_tier"]["Standard"]["due"] == b["due"]
    assert b["by_tier"]["Enterprise"]["late"] + b["by_tier"]["Standard"]["late"] == b["late"]


@needs_db
def test_breach_rate_picking_a_tier_drops_the_split(conn):
    b = D.breach_rate(conn, tier="Enterprise")
    assert b["by_tier"] == {}
    assert b["due"] > 0


def test_flow_shares_are_on_one_scale(conn):
    """A fix's ribbon must fit inside its exception type, or the picture would mislead."""
    flow = D.dashboard(conn)["flow"]
    types = {t["type"]: t["share"] for t in flow["types"]}
    assert sum(types.values()) == pytest.approx(100, abs=0.3)  # each share is rounded to 0.1
    for t in flow["types"]:
        assert len(t["items"]) == t["count"]  # one bar per exception
    for t, share in types.items():
        assert sum(f["share"] for f in flow["fixes"] if f["type"] == t) <= share + 0.2


def test_every_reason_has_a_rule_and_a_fix():
    assert set(D.RULE_TEXT) == set(FIX_TEXT)


# ---------- the work queue ----------

@needs_db
def test_queue_is_sorted_by_money_in_sql(conn):
    ids = [r["id"] for r in D.dashboard(conn)["queue"]]
    expected = [r[0] for r in conn.execute(
        "SELECT exception_id FROM exceptions"
        " ORDER BY counted_cents DESC, exposure_cents DESC, order_id, exception_id").fetchall()]
    assert ids == expected


def _keys(obj):
    """Every dict key anywhere in a nested structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


@needs_db
def test_no_raw_cents_field_leaves_the_api(conn):
    # Money is only ever a formatted string; no *_cents integer field is exposed for the
    # browser to re-format or do arithmetic on. (The reconcile 'detail' text may contain the
    # word "cents" as prose; that is display text from Python, so we check keys, not substrings.)
    d = D.dashboard(conn)
    assert not [k for k in _keys(d) if "cents" in k]
    detail = D.exception_detail(conn, d["queue"][0]["id"])
    assert not [k for k in _keys(detail) if "cents" in k]


# ---------- quarantine ----------

@needs_db
def test_no_exception_detail_says_cents(conn):
    """Record details read money in dollars, never raw cents. Covers every reason on real data."""
    details = [r[0] for r in conn.execute("SELECT detail FROM exceptions").fetchall()]
    offenders = [d for d in details if "cent" in d.lower()]
    assert offenders == [], offenders


@needs_db
def test_no_exception_detail_has_a_clock_duration(conn):
    """Durations read in plain words ('3 days and 17 hours'), never as HH:MM:SS."""
    details = [r[0] for r in conn.execute("SELECT detail FROM exceptions").fetchall()]
    offenders = [d for d in details if re.search(r"\d{1,2}:\d{2}:\d{2}", d)]
    assert offenders == [], offenders


@needs_db
def test_late_detail_reads_in_plain_words(conn):
    one = conn.execute("SELECT detail FROM exceptions WHERE reason='late_delivered'"
                       " ORDER BY counted_cents DESC LIMIT 1").fetchone()[0]
    assert not re.search(r"\d{1,2}:\d{2}:\d{2}", one)
    assert re.search(r"\d+ (hour|day)s?", one), one


@needs_db
def test_overcharge_detail_shows_dollars(conn):
    one = conn.execute("SELECT detail FROM exceptions WHERE reason='above_contract' LIMIT 1").fetchone()[0]
    assert "cent" not in one.lower()
    assert "invoiced vs" in one and "contracted" in one
    assert re.search(r"\$\d[\d,]*\.\d{2} invoiced vs \$\d[\d,]*\.\d{2} contracted", one), one


@needs_db
def test_quarantine_lists_every_rejected_row(conn):
    q = D.quarantine_list(conn)
    assert len(q) == conn.execute("SELECT count(*) FROM quarantine").fetchone()[0] == 16
    assert all(r["reason"] and r["reason_code"] and r["record"] for r in q)


# ---------- detail ----------

@needs_db
def test_detail_for_a_missing_id_is_none(conn):
    assert D.exception_detail(conn, 10 ** 9) is None


@needs_db
def test_orphan_detail_shows_no_erp_record(conn):
    oid = conn.execute("SELECT exception_id FROM exceptions WHERE reason='orphan_invoice' LIMIT 1").fetchone()[0]
    det = D.exception_detail(conn, oid)
    assert det["erp"]["present"] is False
    assert any(f["mismatch"] for f in det["erp"]["fields"])
    assert any(inv["mismatch"] for inv in det["invoice"]["invoices"])


# ---------- mismatch marking (no database) ----------

def _dt(h):
    return datetime(2026, 12, 10, h, tzinfo=timezone.utc)


def test_mismatch_above_contract_marks_rate_and_invoice():
    exc = {"invoice_id": "INV-1", "reason": "above_contract"}
    m = D._mismatch_sets("above_contract", exc, {"status": "Active", "carrier": "FFX"}, [],
                         [{"invoice_id": "INV-1", "kind": "charge", "carrier": "FFX"}])
    assert m.get("contracted") is True
    assert "INV-1" in m["invoice_ids"]


def test_mismatch_billed_twice_marks_first_and_duplicate():
    invoices = [
        {"invoice_id": "INV-A", "kind": "charge", "carrier": "FFX", "invoiced_at": _dt(1)},
        {"invoice_id": "INV-B", "kind": "charge", "carrier": "FFX", "invoiced_at": _dt(5)},
    ]
    m = D._mismatch_sets("billed_twice", {"invoice_id": "INV-B"},
                         {"status": "Active", "carrier": "FFX"}, [], invoices)
    assert m["invoice_ids"] == {"INV-A", "INV-B"}


def test_mismatch_late_undelivered_marks_promise_and_last_event():
    events = [{"status": "PickedUp", "event_ts": _dt(1)}, {"status": "Delayed", "event_ts": _dt(9)}]
    m = D._mismatch_sets("late_undelivered", {"invoice_id": None},
                         {"status": "Active", "carrier": "FFX"}, events, [])
    assert m.get("promised") is True
    assert m["event_rows"] == {1}


def test_mismatch_status_conflict_cancelled_marks_status_and_delivered():
    events = [{"status": "Delivered", "event_ts": _dt(2)}]
    m = D._mismatch_sets("status_conflict", {"invoice_id": None},
                         {"status": "Cancelled", "carrier": "FFX"}, events, [])
    assert m.get("erp_status") is True
    assert m["event_rows"] == {0}
    assert "promised" not in m  # a conflict is not a late delivery


def test_mismatch_orphan_tracking_marks_every_event():
    events = [{"status": "InTransit", "event_ts": _dt(1)}, {"status": "Delivered", "event_ts": _dt(3)}]
    m = D._mismatch_sets("orphan_tracking", {"invoice_id": None}, None, events, [])
    assert m["event_rows"] == {0, 1}


def test_mismatch_carrier_disagreement_is_flagged():
    m = D._mismatch_sets("above_contract", {"invoice_id": "INV-1"},
                         {"status": "Active", "carrier": "FFX"}, [],
                         [{"invoice_id": "INV-1", "kind": "charge", "carrier": "BAR"}])
    assert m.get("carrier") is True


# ---------- the frontend displays money but never computes it ----------

def test_frontend_never_does_money_math():
    forbidden = ["toFixed", "parseFloat", "_cents", " cents", "/ 100", "/100", "* 100", "*100", "Number("]
    money_literal = re.compile(r"\$\d")
    files = list((ROOT / "web" / "src").rglob("*.js")) + list((ROOT / "web" / "src").rglob("*.jsx"))
    assert files, "no frontend source found"
    for path in files:
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in text, f"{path.name} contains {token!r}"
        assert not money_literal.search(text), f"{path.name} has a money literal"


# ---------- the frontend builds (opt in: slow, needs npm) ----------

@pytest.mark.skipif(not os.environ.get("RUN_WEB_BUILD") or not shutil.which("npm"),
                    reason="set RUN_WEB_BUILD=1 and have npm on PATH")
def test_web_builds():
    web = ROOT / "web"
    subprocess.run([shutil.which("npm"), "run", "build"], cwd=web, check=True,
                   capture_output=True, timeout=300)
    assert (web / "dist" / "index.html").exists()
