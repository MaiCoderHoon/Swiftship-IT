"""Read-only data for the live dashboard. Every dollar figure is summed here, in SQL,
and handed to the page as ready-made text. The page does no arithmetic.

Three things the app serves:
  - dashboard(conn, carrier, tier, exception_type): KPIs, money cards, flow, work queue.
  - exception_detail(conn, exception_id): the ERP, tracking and invoice records side by
    side, with the mismatched fields marked (the marking is decided here, not in the page).
  - quarantine_list(conn): the rejected records with their exact reason.

Filters (see docs/designs/live-dashboard.md, decision 3):
  - carrier and tier change every figure except the quarantined count.
  - exception type changes the money cards and the work queue only.
"""
from api.reconcile import STALL_HOURS, TOLERANCE_PCT
from api.report import FIX_TEXT, usd

TYPE_LABELS = {
    "sla_breach": "SLA breach",
    "billing_overcharge": "Billing overcharge",
    "stalled_shipment": "Stalled shipment",
    "orphan_conflict": "Orphan / conflict",
}
# In-transit statuses, as in reconcile.py. Kept here only to name the last event in a detail view.
IN_TRANSIT = ("InTransit", "OutForDelivery", "Delayed")

# Why each reason is flagged, and what its money figure means. These describe the rules in
# reconcile.py (see docs/part-b-notes.md); they do not apply them.
PENALTY_MONEY = "The SLA penalty: a percentage of the order value, set by customer tier. The rate is an assumption to confirm."
NO_MONEY_YET = "Nothing is counted at risk, because no penalty or bill is tied to this problem. Value exposed is the whole order value."
RULE_TEXT = {
    "late_delivered": ("The carrier's Delivered time is later than the time promised in the ERP.", PENALTY_MONEY),
    "late_undelivered": ("The promised time has passed and tracking has no Delivered event.", PENALTY_MONEY),
    "above_contract": (f"The invoice is more than {TOLERANCE_PCT}% above the contracted rate.",
                       "The part of the invoice above the contracted rate."),
    "billed_twice": ("The order already has an earlier charge, so this one is treated as a duplicate.",
                     "The whole second invoice."),
    "billed_cancelled": ("The ERP says the order was cancelled, but a charge was invoiced.", "The whole invoice."),
    "no_update_48h": (f"The shipment is in transit and has had no tracking update for over {STALL_HOURS} hours.", NO_MONEY_YET),
    "status_conflict": ("Tracking says Delivered, but the ERP status or a later tracking event says otherwise.", NO_MONEY_YET),
    "orphan_invoice": ("The invoice names an order that does not exist in the ERP.",
                       "The whole invoice if it is a charge. A refund claim counts as zero."),
    "orphan_tracking": ("The tracking events name an order that does not exist in the ERP.",
                        "No money is known, because there is no order and no invoice to size it."),
}


# ---------- filters ----------

def _exc_where(carrier=None, tier=None, exception_type=None):
    """A WHERE fragment and its parameters for the exceptions table."""
    clauses, params = [], []
    if carrier:
        clauses.append("carrier = %s")
        params.append(carrier)
    if tier:
        clauses.append("tier = %s")
        params.append(tier)
    if exception_type:
        clauses.append("exception_type = %s")
        params.append(exception_type)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def _orders_where(carrier=None, tier=None):
    """Same idea for the orders table. 'Unassigned' means a NULL carrier."""
    clauses, params = [], []
    if carrier == "Unassigned":
        clauses.append("carrier IS NULL")
    elif carrier:
        clauses.append("carrier = %s")
        params.append(carrier)
    if tier:
        clauses.append("tier = %s")
        params.append(tier)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def _one(conn, sql, params):
    return conn.execute(sql, params).fetchone()


def _rows(conn, sql, params=()):
    cur = conn.execute(sql, params)
    names = [d.name for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


# ---------- the dashboard ----------

def as_of(conn):
    return _one(conn, "SELECT max(as_of) FROM exceptions", [])[0]


def money_cards(conn, carrier=None, tier=None, exception_type=None):
    """At risk responds to all three filters. Disputed and credited: no data yet, so $0.00."""
    where, params = _exc_where(carrier, tier, exception_type)
    at_risk, exposed = _one(conn,
        "SELECT coalesce(sum(counted_cents),0), coalesce(sum(exposure_cents),0) FROM exceptions" + where, params)
    return {
        "at_risk": usd(at_risk),
        "value_exposed": usd(exposed),
        "disputed": usd(0),
        "credited": usd(0),
        "note": "Disputed and credited: no dispute data recorded yet.",
    }


def by_carrier(conn, carrier=None, tier=None, exception_type=None):
    """Money at risk per carrier, largest first. Takes the same filters as the headline figure,
    so the rows always add up to it."""
    where, params = _exc_where(carrier, tier, exception_type)
    rows = _rows(conn,
        "SELECT carrier, count(*) AS n, sum(counted_cents) AS cents FROM exceptions" + where +
        " GROUP BY carrier ORDER BY cents DESC, carrier", params)
    return [{"carrier": r["carrier"], "count": r["n"], "at_risk": usd(r["cents"])} for r in rows]


def breach_rate(conn, carrier=None, tier=None):
    """Late Active orders over Active orders that are due (delivered, or the promise has
    passed). Responds to carrier and tier only. Shown with both counts, overall and by tier."""
    cutoff = as_of(conn)

    def counts(extra_tier=None):
        w, p = _orders_where(carrier, extra_tier or tier)
        base = "FROM orders o" + w + (" AND " if w else " WHERE ") + "o.status = 'Active'"
        due = _one(conn, "SELECT count(*) " + base + """
            AND (o.promised_at < %s OR EXISTS
                 (SELECT 1 FROM tracking_events t WHERE t.order_id = o.order_id AND t.status='Delivered'))""",
            p + [cutoff])[0]
        late = _one(conn, "SELECT count(DISTINCT o.order_id) " + base + """
            AND EXISTS (SELECT 1 FROM exceptions e WHERE e.order_id = o.order_id
                        AND e.exception_type='sla_breach')""", p)[0]
        return late, due

    def pack(late, due):
        pct = (late / due * 100) if due else 0.0
        return {"rate": f"{pct:.1f}%", "late": late, "due": due}

    late, due = counts()
    out = pack(late, due)
    out["by_tier"] = {}
    if not tier:  # the split only makes sense when a tier is not already picked
        for t in ("Enterprise", "Standard"):
            out["by_tier"][t] = pack(*counts(extra_tier=t))
    return out


def overcharges(conn, carrier=None, tier=None):
    """Count and dollars of billing overcharges. Responds to carrier and tier only."""
    where, params = _exc_where(carrier, tier, "billing_overcharge")
    n, cents = _one(conn,
        "SELECT count(*), coalesce(sum(counted_cents),0) FROM exceptions" + where, params)
    return {"count": n, "dollars": usd(cents)}


def quarantined_count(conn):
    """Never changes with a filter: it is about the raw data, not the exceptions."""
    return _one(conn, "SELECT count(*) FROM quarantine", [])[0]


def work_queue(conn, carrier=None, tier=None, exception_type=None):
    """Every exception, most money at risk first, then most value exposed. Sorted in SQL."""
    where, params = _exc_where(carrier, tier, exception_type)
    rows = _rows(conn,
        "SELECT exception_id, exception_type, reason, order_id, invoice_id, carrier, tier,"
        " counted_cents, exposure_cents, detail FROM exceptions" + where +
        " ORDER BY counted_cents DESC, exposure_cents DESC, order_id, exception_id", params)
    weights = _weights([r["counted_cents"] for r in rows])
    return [{
        "id": r["exception_id"],
        "type": r["exception_type"],
        "type_label": TYPE_LABELS[r["exception_type"]],
        "reason": r["reason"],
        "order_id": r["order_id"],
        "invoice_id": r["invoice_id"],
        "carrier": r["carrier"],
        "tier": r["tier"],
        "at_risk": usd(r["counted_cents"]),
        "value_exposed": usd(r["exposure_cents"]),
        "detail": r["detail"],
        "weight": w,                         # bar length only
        "priced": r["counted_cents"] > 0,    # false: exposed, but no money counted at risk
    } for r, w in zip(rows, weights)]


def _weights(values):
    """Turn a list of cents into integer weights 0-100 of the largest, for bar sizing.
    This is layout sizing, not a money figure: the dollars are shown as their own text."""
    top = max(values) if values else 0
    return [int(round(v / top * 100)) if top else 0 for v in values]


def _share(cents, total):
    """Percent of all money at risk, for ribbon thickness. Layout sizing, like _weights, but on
    one scale, so a fix's ribbon is exactly as thick as its part of the exception type."""
    return round(float(cents) / float(total) * 100, 1) if total else 0


def flow(conn, carrier=None, tier=None):
    """3 systems -> 4 exception types -> top 3 fixes. Responds to carrier and tier only."""
    where, params = _exc_where(carrier, tier, None)
    types = _rows(conn,
        "SELECT exception_type, count(*) AS n, coalesce(sum(counted_cents),0) AS cents"
        " FROM exceptions" + where + " GROUP BY 1", params)
    by_type = {t["exception_type"]: t for t in types}
    type_cents = [by_type.get(k, {}).get("cents", 0) for k in TYPE_LABELS]
    type_w = _weights(type_cents)
    total = sum(type_cents)
    # One bar per exception, so the page can show whether the money sits in a few or in many.
    items = work_queue(conn, carrier, tier)
    type_nodes = [{
        "type": k, "label": TYPE_LABELS[k],
        "count": int(by_type.get(k, {}).get("n", 0)),
        "at_risk": usd(by_type.get(k, {}).get("cents", 0)),
        "weight": w, "share": _share(by_type.get(k, {}).get("cents", 0), total),
        "items": [{key: r[key] for key in ("id", "order_id", "at_risk", "value_exposed", "weight", "priced")}
                  for r in items if r["type"] == k],
    } for k, w in zip(TYPE_LABELS, type_w)]

    fixes = _rows(conn,
        "SELECT reason, min(exception_type) AS type, count(DISTINCT order_id) FILTER (WHERE counted_cents > 0) AS orders,"
        " sum(counted_cents) AS cents FROM exceptions" + where +
        " GROUP BY 1 HAVING sum(counted_cents) > 0 ORDER BY 4 DESC, 1 LIMIT 3", params)
    fix_w = _weights([f["cents"] for f in fixes])
    fix_nodes = [{
        "rank": i + 1, "reason": f["reason"], "type": f["type"], "label": FIX_TEXT.get(f["reason"], f["reason"]),
        "orders": int(f["orders"]), "at_risk": usd(f["cents"]), "weight": w,
        "share": _share(f["cents"], total),
    } for i, (f, w) in enumerate(zip(fixes, fix_w))]

    # Which systems each exception type reads. No dollar is split across systems.
    reads = {
        "sla_breach": ["erp", "tracking"],
        "billing_overcharge": ["erp", "invoice"],
        "stalled_shipment": ["erp", "tracking"],
        "orphan_conflict": ["erp", "tracking", "invoice"],
    }
    return {
        "systems": [{"key": "erp", "label": "ERP orders"},
                    {"key": "tracking", "label": "Carrier tracking"},
                    {"key": "invoice", "label": "Billing / invoices"}],
        "types": type_nodes,
        "fixes": fix_nodes,
        "reads": reads,
    }


def filter_options(conn):
    """The values the selectors offer, read from the data."""
    carriers = [r[0] for r in conn.execute(
        "SELECT DISTINCT carrier FROM exceptions ORDER BY 1").fetchall()]
    tiers = [r[0] for r in conn.execute(
        "SELECT DISTINCT tier FROM exceptions WHERE tier IS NOT NULL ORDER BY 1").fetchall()]
    types = [{"value": k, "label": v} for k, v in TYPE_LABELS.items()]
    return {"carriers": carriers, "tiers": tiers, "types": types}


def dashboard(conn, carrier=None, tier=None, exception_type=None):
    """Everything the page needs for the current filters, as ready-made text."""
    stamp = as_of(conn)
    if stamp is None:
        return None
    from datetime import timezone
    money = money_cards(conn, carrier, tier, exception_type)
    return {
        "as_of": f"{stamp.astimezone(timezone.utc):%d %b %Y %H:%M} UTC",
        "filters": {"carrier": carrier, "tier": tier, "exception_type": exception_type},
        "options": filter_options(conn),
        "money": money,
        "kpis": {
            "at_risk": money["at_risk"],
            "breach_rate": breach_rate(conn, carrier, tier),
            "overcharges": overcharges(conn, carrier, tier),
            "quarantined": quarantined_count(conn),
        },
        "by_carrier": by_carrier(conn, carrier, tier, exception_type),
        "flow": flow(conn, carrier, tier),
        "queue": work_queue(conn, carrier, tier, exception_type),
    }


# ---------- one exception, three systems side by side ----------

def _field(label, value, mismatch=False):
    return {"label": label, "value": value, "mismatch": mismatch}


def exception_detail(conn, exception_id):
    """The ERP, tracking and invoice records for one exception, with mismatches marked.
    Returns None if the exception id is not found (e.g. the report was rebuilt)."""
    exc = _rows(conn, "SELECT * FROM exceptions WHERE exception_id = %s", [exception_id])
    if not exc:
        return None
    exc = exc[0]
    order = _rows(conn, "SELECT * FROM orders WHERE order_id = %s", [exc["order_id"]])
    order = order[0] if order else None
    events = _rows(conn, "SELECT status, event_ts FROM tracking_events WHERE order_id = %s"
                         " ORDER BY event_ts, seq", [exc["order_id"]])
    invoices = _rows(conn, "SELECT invoice_id, kind, carrier, amount_cents, invoiced_at FROM invoices"
                           " WHERE order_id = %s ORDER BY invoiced_at, invoice_id", [exc["order_id"]])

    reason = exc["reason"]
    mismatch = _mismatch_sets(reason, exc, order, events, invoices)

    erp = {"present": order is not None, "title": "ERP order", "fields": []}
    if order is not None:
        erp["fields"] = [
            _field("Order ID", order["order_id"]),
            _field("Status", order["status"], "erp_status" in mismatch),
            _field("Promised", _ts(order["promised_at"]), "promised" in mismatch),
            _field("Order value", usd(order["order_value_cents"])),
            _field("Contracted rate",
                   usd(order["contracted_rate_cents"]) if order["contracted_rate_cents"] is not None else "none on record",
                   "contracted" in mismatch),
            _field("Customer tier", order["tier"]),
            _field("Carrier", order["carrier"] or "Unassigned", "carrier" in mismatch),
        ]
    else:
        erp["fields"] = [_field("Order ID", exc["order_id"], True),
                         _field("Record", "no matching order in the ERP", True)]

    tracking = {"present": bool(events), "title": "Carrier tracking", "events": [
        {"status": e["status"], "time": _ts(e["event_ts"]),
         "mismatch": i in mismatch.get("event_rows", set())}
        for i, e in enumerate(events)
    ]}
    if not events:
        tracking["events"] = []
        tracking["empty"] = ("no tracking events for this order"
                             if order is not None else "no tracking events on record")

    invoice = {"present": bool(invoices), "title": "Billing / invoices", "invoices": [
        {"invoice_id": inv["invoice_id"], "kind": inv["kind"],
         "carrier": inv["carrier"] or "Unassigned", "amount": usd(inv["amount_cents"]),
         "date": _ts(inv["invoiced_at"]),
         "mismatch": inv["invoice_id"] in mismatch.get("invoice_ids", set()),
         "carrier_mismatch": "carrier" in mismatch and bool(inv["carrier"]) and order is not None
                             and inv["carrier"] != order["carrier"]}
        for inv in invoices
    ]}
    if not invoices:
        invoice["empty"] = "no invoices for this order"

    return {
        "id": exc["exception_id"],
        "type": exc["exception_type"],
        "type_label": TYPE_LABELS[exc["exception_type"]],
        "reason": reason,
        "order_id": exc["order_id"],
        "carrier": exc["carrier"],
        "tier": exc["tier"],
        "at_risk": usd(exc["counted_cents"]),
        "value_exposed": usd(exc["exposure_cents"]),
        "detail": exc["detail"],
        "rule": RULE_TEXT[reason][0],
        "money_basis": RULE_TEXT[reason][1],
        "fix": FIX_TEXT[reason],
        "erp": erp,
        "tracking": tracking,
        "invoice": invoice,
    }


def _ts(dt):
    from datetime import timezone
    return f"{dt.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC"


def _mismatch_sets(reason, exc, order, events, invoices):
    """Which fields to mark, chosen by the stored reason. Returns a dict of marker keys
    plus 'event_rows' (indices into events) and 'invoice_ids'."""
    m = {"event_rows": set(), "invoice_ids": set()}

    def mark_event(predicate):
        for i, e in enumerate(events):
            if predicate(e):
                m["event_rows"].add(i)

    if reason == "above_contract":
        m["contracted"] = True
        if exc["invoice_id"]:
            m["invoice_ids"].add(exc["invoice_id"])
    elif reason == "billed_cancelled":
        m["erp_status"] = True
        if exc["invoice_id"]:
            m["invoice_ids"].add(exc["invoice_id"])
    elif reason == "billed_twice":
        charges = sorted((c for c in invoices if c["kind"] == "charge"),
                         key=lambda c: (c["invoiced_at"], c["invoice_id"]))
        if charges:
            m["invoice_ids"].add(charges[0]["invoice_id"])  # the first (real) charge
        if exc["invoice_id"]:
            m["invoice_ids"].add(exc["invoice_id"])          # the duplicate
    elif reason in ("late_delivered", "status_conflict"):
        if reason == "late_delivered":
            m["promised"] = True
        delivered = next((e for e in events if e["status"] == "Delivered"), None)
        if delivered:
            mark_event(lambda e: e["status"] == "Delivered")
        if reason == "status_conflict":
            if order is not None and order["status"] == "Cancelled":
                m["erp_status"] = True
            if delivered:  # events after Delivered that say otherwise
                mark_event(lambda e: e["event_ts"] > delivered["event_ts"] and e["status"] != "Delivered")
    elif reason == "late_undelivered":
        m["promised"] = True
        if events:
            m["event_rows"].add(len(events) - 1)  # the last event by time
    elif reason == "no_update_48h":
        if events:
            m["event_rows"].add(len(events) - 1)
    elif reason == "orphan_invoice":
        if exc["invoice_id"]:
            m["invoice_ids"].add(exc["invoice_id"])
    elif reason == "orphan_tracking":
        for i in range(len(events)):
            m["event_rows"].add(i)

    # An invoice carrier that disagrees with the ERP carrier is always worth marking.
    if order is not None:
        for inv in invoices:
            if inv["carrier"] and inv["carrier"] != order["carrier"]:
                m["carrier"] = True
    return m


# ---------- quarantine ----------

def quarantine_list(conn):
    """The rejected records, newest batch first, with the exact reason and the raw record."""
    rows = _rows(conn,
        "SELECT quarantine_id, source, reason, raw_record, batch_id FROM quarantine"
        " ORDER BY source, quarantine_id")
    return [{
        "id": r["quarantine_id"],
        "source": r["source"],
        "reason": r["reason"],
        "reason_code": r["reason"].split(":", 1)[0] if ":" in r["reason"] else r["reason"],
        "record": r["raw_record"],
    } for r in rows]
