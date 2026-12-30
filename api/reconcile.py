"""Part B: find the four exception types and size the money. Money is whole cents.

Only this file and report.py calculate dollars. Run: python -m api.report
"""
import re
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"

# ASSUMPTIONS (the brief gives no numbers): 5% over the contracted rate is tolerated; a shipment
# is stalled after 48 hours with no update, as the brief says.
TOLERANCE_PCT = 5
STALL_HOURS = 48
IN_TRANSIT = ("InTransit", "OutForDelivery", "Delayed")  # PickedUp has not left yet


# The as-of date and SLA penalty rates are written only in the 'Assumptions' section of README.md.
# The penalty rates are ASSUMPTIONS to confirm with SwiftShip: the brief gives none.

def _readme_value(pattern, example):
    m = re.search(pattern, README.read_text(encoding="utf-8"), re.M)
    if not m:
        raise RuntimeError(f"README.md has no line like '{example}'")
    return m


def read_as_of() -> datetime:
    m = _readme_value(r"^- As-of date:\s*(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})\s+UTC", "- As-of date: YYYY-MM-DD HH:MM UTC")
    return datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}").replace(tzinfo=timezone.utc)


def read_penalty_pct() -> dict:
    """{'Enterprise': percent, 'Standard': percent} of order value."""
    return {tier: Decimal(_readme_value(rf"^- SLA penalty, {tier}:\s*(\d+(?:\.\d+)?)%",
                                        f"- SLA penalty, {tier}: N% of order value").group(1))
            for tier in ("Enterprise", "Standard")}


def penalty_cents(order_value_cents, pct) -> int:
    """pct percent of the order value, in whole cents, rounding half up."""
    return int((Decimal(order_value_cents) * pct / 100).quantize(Decimal("1"), ROUND_HALF_UP))


def human_duration(delta) -> str:
    """A timedelta in plain words: '19 hours', '1 day and 8 hours', '3 days and 17 hours'.
    Display only; seconds are dropped. No calculation depends on this."""
    minutes = int(delta.total_seconds() // 60)
    days, rem = divmod(minutes, 1440)
    hours, mins = divmod(rem, 60)
    parts = []
    for n, unit in ((days, "day"), (hours, "hour"), (mins, "minute")):
        if n:
            parts.append(f"{n} {unit}" + ("s" if n != 1 else ""))
    return " and ".join(parts) if parts else "less than a minute"


def find_exceptions(orders, events, invoices, as_of, penalty_pct=None):
    """Pure function, no database. Returns a list of dicts, one per exception.

    orders:   dicts with order_id, promised_at, order_value_cents, contracted_rate_cents, tier, carrier, status
    events:   dicts with order_id, status, event_ts
    invoices: dicts with invoice_id, order_id, carrier, kind, amount_cents, invoiced_at

    exposure_cents = value exposed. counted_cents = money at risk, the part added to totals.
    """
    from api.report import usd  # lazy: report imports this module, so a top-level import loops
    penalty_pct = penalty_pct or read_penalty_pct()
    by_id = {o["order_id"]: o for o in orders}
    events_by_order, invoices_by_order = {}, {}
    for e in events:
        events_by_order.setdefault(e["order_id"], []).append(e)
    for i in invoices:
        invoices_by_order.setdefault(i["order_id"], []).append(i)

    out = []

    def add(type_, reason, order_id, exposure, detail, order=None, invoice=None, carrier=None):
        out.append({"exception_type": type_, "reason": reason, "order_id": order_id,
                    "invoice_id": invoice["invoice_id"] if invoice else None,
                    "carrier": carrier or (order or {}).get("carrier") or "Unassigned",
                    "tier": order["tier"] if order else None,
                    "exposure_cents": exposure, "detail": detail,
                    # Counted only when there is a penalty or an invoice. Stalled and status
                    # conflicts have neither yet, so they show their value but count $0.
                    "counted_cents": exposure if invoice or type_ == "sla_breach" else 0})

    # ---- per order: status conflict, SLA breach, stalled ----
    for o in orders:
        evs = sorted(events_by_order.get(o["order_id"], []), key=lambda e: e["event_ts"])  # by time, not arrival
        delivered = [e for e in evs if e["status"] == "Delivered"]
        value = o["order_value_cents"]
        penalty = penalty_cents(value, penalty_pct[o["tier"]])  # one SLA row per order at most

        # Conflict: an event after Delivered that is not Delivered, or a cancelled order that was delivered.
        if delivered and any(e["event_ts"] > delivered[0]["event_ts"] and e["status"] != "Delivered" for e in evs):
            add("orphan_conflict", "status_conflict", o["order_id"], value,
                "tracking says Delivered, then a later event says it is not", o)
        elif delivered and o["status"] == "Cancelled":
            add("orphan_conflict", "status_conflict", o["order_id"], value,
                "ERP says Cancelled but tracking says Delivered", o)

        if o["status"] == "Active":
            if delivered and delivered[0]["event_ts"] > o["promised_at"]:
                late = delivered[0]["event_ts"] - o["promised_at"]
                add("sla_breach", "late_delivered", o["order_id"], penalty,
                    f"{o['tier']}: delivered {human_duration(late)} after the promised time", o)
            elif not delivered and as_of > o["promised_at"]:
                add("sla_breach", "late_undelivered", o["order_id"], penalty,
                    f"{o['tier']}: not delivered, promised time passed {human_duration(as_of - o['promised_at'])} ago", o)
            if not delivered and evs and evs[-1]["status"] in IN_TRANSIT and as_of - evs[-1]["event_ts"] > timedelta(hours=STALL_HOURS):
                add("stalled_shipment", "no_update_48h", o["order_id"], value,
                    f"last update {evs[-1]['status']} at {evs[-1]['event_ts']:%Y-%m-%d %H:%M}, "
                    f"{human_duration(as_of - evs[-1]['event_ts'])} ago", o)

    # ---- per invoice: each invoice gets at most one exception, so it is counted once ----
    for inv in invoices:
        if inv["kind"] != "charge":
            if inv["order_id"] not in by_id:  # an orphan credit: raised, but no money at risk
                add("orphan_conflict", "orphan_invoice", inv["order_id"], 0,
                    f"{inv['invoice_id']} is a refund claim for an order not in the ERP", None, inv, inv["carrier"])
            continue
        o = by_id.get(inv["order_id"])
        amount = inv["amount_cents"]
        if o is None:
            add("orphan_conflict", "orphan_invoice", inv["order_id"], amount,
                f"{inv['invoice_id']} bills an order that is not in the ERP", None, inv, inv["carrier"])
            continue
        charges = sorted((c for c in invoices_by_order[o["order_id"]] if c["kind"] == "charge"),
                         key=lambda c: (c["invoiced_at"], c["invoice_id"]))
        if o["status"] == "Cancelled":
            add("billing_overcharge", "billed_cancelled", o["order_id"], amount,
                f"{inv['invoice_id']} bills a cancelled order", o, inv)
        elif charges[0]["invoice_id"] != inv["invoice_id"]:
            add("billing_overcharge", "billed_twice", o["order_id"], amount,
                f"{inv['invoice_id']} is a second charge; first is {charges[0]['invoice_id']}", o, inv)
        elif o["contracted_rate_cents"] is not None and amount * 100 > o["contracted_rate_cents"] * (100 + TOLERANCE_PCT):
            add("billing_overcharge", "above_contract", o["order_id"], amount - o["contracted_rate_cents"],
                f"{inv['invoice_id']} is {usd(amount)} invoiced vs {usd(o['contracted_rate_cents'])} contracted "
                f"(tolerance {TOLERANCE_PCT}%)", o, inv)

    # ---- orphan tracking: events for an order that is not in the ERP (no money known) ----
    for order_id, evs in sorted(events_by_order.items()):
        if order_id not in by_id:
            add("orphan_conflict", "orphan_tracking", order_id, 0,
                f"{len(evs)} tracking event(s) for an order not in the ERP")
    return out


def reconcile(conn, as_of=None):
    """Read the three systems, rebuild the exceptions table. Returns the number of rows."""
    as_of = as_of or read_as_of()
    conn.execute((Path(__file__).parent / "schema.sql").read_text())  # safe to repeat
    def rows(sql):
        cur = conn.execute(sql)
        names = [d.name for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    found = find_exceptions(
        rows("SELECT order_id, promised_at, order_value_cents, contracted_rate_cents, tier, carrier, status FROM orders"),
        rows("SELECT order_id, status, event_ts FROM tracking_events"),
        rows("SELECT invoice_id, order_id, carrier, kind, amount_cents, invoiced_at FROM invoices"),
        as_of)
    with conn.transaction():
        conn.execute("DELETE FROM exceptions")
        for e in found:
            conn.execute(
                "INSERT INTO exceptions (exception_type, reason, order_id, invoice_id, carrier, tier,"
                " exposure_cents, counted_cents, detail, as_of) VALUES"
                " (%(exception_type)s, %(reason)s, %(order_id)s, %(invoice_id)s, %(carrier)s, %(tier)s,"
                " %(exposure_cents)s, %(counted_cents)s, %(detail)s, %(as_of)s)", {**e, "as_of": as_of})
    return len(found)
