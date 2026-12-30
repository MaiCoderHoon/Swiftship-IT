"""Part B tests. The rule tests use tiny made-up data (no database). The last tests run the
whole seed through a throwaway schema and compare with data/seed_manifest.json."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from api.reconcile import find_exceptions, read_as_of, reconcile
from tests.test_loader_db import conn, load_everything  # noqa: F401  (conn is a pytest fixture)

AS_OF = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
MANIFEST = json.loads((Path(__file__).resolve().parent.parent / "data" / "seed_manifest.json").read_text())
PLANTED = MANIFEST["planted_for_part_b"]


def hours_before_as_of(h):
    return AS_OF - timedelta(hours=h)


def order(oid="O1", promised=None, status="Active", tier="Standard", value=100_000, rate=10_000, carrier="BAR"):
    return {"order_id": oid, "promised_at": promised or AS_OF + timedelta(days=5), "order_value_cents": value,
            "contracted_rate_cents": rate, "tier": tier, "carrier": carrier, "status": status}


def ev(oid, status, ts):
    return {"order_id": oid, "status": status, "event_ts": ts}


def inv(iid, oid="O1", cents=10_000, kind="charge", at=None, carrier="BAR"):
    return {"invoice_id": iid, "order_id": oid, "carrier": carrier, "kind": kind, "amount_cents": cents,
            "invoiced_at": at or AS_OF - timedelta(days=1)}


def reasons(found):
    return sorted((e["exception_type"], e["reason"]) for e in found)


# ---------- SLA breach ----------

def test_sla_late_delivery_is_flagged_with_tier():
    o = order(promised=hours_before_as_of(100), tier="Enterprise")
    found = find_exceptions([o], [ev("O1", "Delivered", hours_before_as_of(90))], [], AS_OF)
    assert reasons(found) == [("sla_breach", "late_delivered")]
    assert found[0]["tier"] == "Enterprise" and found[0]["counted_cents"] == 100_000


def test_sla_on_time_delivery_is_not_flagged():
    o = order(promised=hours_before_as_of(100))
    assert find_exceptions([o], [ev("O1", "Delivered", hours_before_as_of(110))], [], AS_OF) == []


def test_sla_undelivered_past_promise_is_flagged():
    o = order(promised=hours_before_as_of(10))
    found = find_exceptions([o], [ev("O1", "InTransit", hours_before_as_of(5))], [], AS_OF)
    assert reasons(found) == [("sla_breach", "late_undelivered")]


# ---------- billing overcharge ----------

def test_overcharge_beyond_tolerance_counts_only_the_extra():
    found = find_exceptions([order(rate=10_000)], [], [inv("I1", cents=12_000)], AS_OF)
    assert reasons(found) == [("billing_overcharge", "above_contract")]
    assert found[0]["exposure_cents"] == 2_000


def test_overcharge_within_tolerance_is_fine():
    assert find_exceptions([order(rate=10_000)], [], [inv("I1", cents=10_500)], AS_OF) == []  # exactly 5%


def test_bill_for_cancelled_order_counts_the_whole_invoice():
    found = find_exceptions([order(status="Cancelled")], [], [inv("I1", cents=10_000)], AS_OF)
    assert reasons(found) == [("billing_overcharge", "billed_cancelled")]
    assert found[0]["counted_cents"] == 10_000


def test_second_invoice_for_same_shipment_is_a_duplicate():
    invoices = [inv("I1", at=AS_OF - timedelta(days=3)), inv("I2", at=AS_OF - timedelta(days=1))]
    found = find_exceptions([order()], [], invoices, AS_OF)
    assert [(e["invoice_id"], e["reason"]) for e in found] == [("I2", "billed_twice")]


# ---------- stalled shipment ----------

def test_stalled_after_48_hours_in_transit():
    found = find_exceptions([order()], [ev("O1", "InTransit", hours_before_as_of(49))], [], AS_OF)
    assert reasons(found) == [("stalled_shipment", "no_update_48h")]


def test_not_stalled_at_48_hours_or_when_delivered():
    assert find_exceptions([order()], [ev("O1", "InTransit", hours_before_as_of(48))], [], AS_OF) == []
    delivered = [ev("O1", "InTransit", hours_before_as_of(90)), ev("O1", "Delivered", hours_before_as_of(80))]
    assert find_exceptions([order()], delivered, [], AS_OF) == []


def test_events_are_read_by_time_not_arrival_order():
    arrived_wrong = [ev("O1", "InTransit", hours_before_as_of(1)), ev("O1", "PickedUp", hours_before_as_of(60))]
    assert find_exceptions([order()], arrived_wrong, [], AS_OF) == []  # latest by time is 1h ago


# ---------- orphan or conflict ----------

def test_orphan_tracking_and_orphan_invoice():
    found = find_exceptions([], [ev("X9", "InTransit", AS_OF)], [inv("I1", oid="X8", cents=5_000)], AS_OF)
    assert reasons(found) == [("orphan_conflict", "orphan_invoice"), ("orphan_conflict", "orphan_tracking")]
    assert {e["reason"]: e["counted_cents"] for e in found} == {"orphan_invoice": 5_000, "orphan_tracking": 0}


def test_delivered_then_in_transit_is_a_conflict_not_stalled():
    events = [ev("O1", "Delivered", hours_before_as_of(100)), ev("O1", "InTransit", hours_before_as_of(90))]
    assert reasons(find_exceptions([order()], events, [], AS_OF)) == [("orphan_conflict", "status_conflict")]


def test_cancelled_but_delivered_is_a_conflict():
    found = find_exceptions([order(status="Cancelled")], [ev("O1", "Delivered", hours_before_as_of(5))], [], AS_OF)
    assert reasons(found) == [("orphan_conflict", "status_conflict")]


# ---------- never counted twice ----------

def test_an_order_value_is_counted_once_across_sla_and_stalled():
    o = order(promised=hours_before_as_of(10))  # late AND stalled
    found = find_exceptions([o], [ev("O1", "InTransit", hours_before_as_of(60))], [], AS_OF)
    assert reasons(found) == [("sla_breach", "late_undelivered"), ("stalled_shipment", "no_update_48h")]
    assert sum(e["exposure_cents"] for e in found) == 200_000   # exposure shows both
    assert sum(e["counted_cents"] for e in found) == 100_000    # counted adds the order once


def test_each_invoice_is_counted_once_even_if_cancelled_and_duplicated():
    invoices = [inv("I1", at=AS_OF - timedelta(days=3)), inv("I2", at=AS_OF - timedelta(days=1))]
    found = find_exceptions([order(status="Cancelled")], [], invoices, AS_OF)
    assert sorted(e["invoice_id"] for e in found) == ["I1", "I2"]  # one row per invoice
    assert sum(e["counted_cents"] for e in found) == 20_000


# ---------- the real seed, through a throwaway schema ----------

def test_as_of_comes_from_the_readme():
    assert read_as_of() == datetime.fromisoformat(MANIFEST["seed_now"]).replace(tzinfo=timezone.utc)


def test_seed_matches_the_planted_scenarios(conn):
    load_everything(conn)
    reconcile(conn)
    rows = conn.execute("SELECT exception_type, reason, order_id FROM exceptions").fetchall()
    def orders_for(reason):
        return sorted(o for t, r, o in rows if r == reason)
    assert orders_for("late_delivered") == PLANTED["scenarios"]["late_delivered"]
    assert orders_for("no_update_48h") == PLANTED["scenarios"]["stalled"]
    assert orders_for("status_conflict") == sorted(PLANTED["scenarios"]["conflict"] + [PLANTED["cancelled_but_delivered"]])
    assert orders_for("billed_twice") == PLANTED["duplicate_shipment_invoices_for_orders"]
    assert orders_for("above_contract") == sorted(PLANTED["overcharged_orders_pct_over_contract"])
    assert orders_for("billed_cancelled") == PLANTED["scenarios"]["cancelled"]


def test_seed_never_counts_an_order_value_or_invoice_twice(conn):
    load_everything(conn)
    reconcile(conn)
    # Order-value money: at most one counted row per order among conflict / SLA / stalled.
    dup = conn.execute("""SELECT order_id FROM exceptions WHERE counted_cents > 0 AND invoice_id IS NULL
                          AND reason NOT IN ('orphan_tracking') GROUP BY order_id HAVING count(*) > 1""").fetchall()
    assert dup == []
    # Invoice money: at most one exception row per invoice.
    dup = conn.execute("SELECT invoice_id FROM exceptions WHERE invoice_id IS NOT NULL "
                       "GROUP BY invoice_id HAVING count(*) > 1").fetchall()
    assert dup == []
    # Running it again changes nothing.
    before = conn.execute("SELECT count(*), sum(counted_cents) FROM exceptions").fetchone()
    reconcile(conn)
    assert conn.execute("SELECT count(*), sum(counted_cents) FROM exceptions").fetchone() == before
