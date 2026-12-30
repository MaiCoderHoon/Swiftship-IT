"""Generate the messy seed dataset. Same output every run (fixed random seed).

    python scripts/generate_seed.py

Writes to data/: erp_orders.csv, erp_orders.json, tracking_events.json,
invoices.json, invoices.csv, seed_manifest.json.

The manifest says what the loader MUST do with this data, so tests can check it.
All money here is built from whole cents. Timestamps without a zone are UTC.
"""
import csv
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api.fx import RATES_TO_USD  # noqa: E402
from api.reconcile import read_as_of  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data"
rng = random.Random(20261231)

# The pretend "today". Part B stalled / late checks measure against this, not the real clock.
SEED_NOW = read_as_of().replace(tzinfo=None)  # from README.md
H = timedelta(hours=1)

CARRIERS = ["FFX", "BAR", "NST", "ZPH"]


# ---------- formatting helpers (this is where the mess comes from) ----------

def fmt_date(dt, allow_epoch=False):
    """Format a datetime in one of several styles. Slash dates only when day > 12,
    so day/month vs month/day is never ambiguous in this seed."""
    styles = ["iso", "isoz", "mon", "dmy"] + (["epoch"] if allow_epoch else [])
    style = rng.choice(styles)
    if style == "dmy" and dt.day <= 12:
        style = "iso"
    if style == "iso":
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    if style == "isoz":
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    if style == "mon":
        return dt.strftime("%b %d, %Y %H:%M")
    if style == "dmy":
        return dt.strftime("%d/%m/%Y %H:%M")
    return int(dt.replace(tzinfo=timezone.utc).timestamp())


def money(cents, currency="USD", style=None):
    """Turn whole cents (USD) into a messy amount string in `currency`."""
    rate = RATES_TO_USD[currency]
    local = int((Decimal(cents) / rate).quantize(Decimal("1"), ROUND_HALF_UP))
    text = f"{local // 100}.{local % 100:02d}"
    if currency != "USD":
        return f"{currency} {text}"
    style = style or rng.choice(["plain", "dollar"])
    return f"${local // 100:,}.{local % 100:02d}" if style == "dollar" else text


def usd(cents):
    return f"{cents // 100}.{cents % 100:02d}"


# ---------- orders: build the clean truth first ----------

N_ORDERS = 56
order_ids = [f"ORD-{1001 + i}" for i in range(N_ORDERS)]
cancelled = set(rng.sample(order_ids, 3))
active = [o for o in order_ids if o not in cancelled]

# Every active order gets one planned story. Part B should find exactly these.
plan = (["late_delivered"] * 9 + ["late_undelivered"] * 4 + ["stalled"] * 6
        + ["in_flight"] * 6 + ["conflict"] * 3)
plan += ["on_time"] * (len(active) - len(plan))
rng.shuffle(plan)
scenario = dict(zip(active, plan))
for o in cancelled:
    scenario[o] = "cancelled"

orders = {}
for oid in order_ids:
    sc = scenario[oid]
    if sc in ("stalled", "in_flight"):
        promised = SEED_NOW + timedelta(hours=rng.randint(24, 96))
    elif sc == "late_undelivered":
        promised = SEED_NOW - timedelta(hours=rng.randint(30, 80))
    else:
        promised = datetime(2026, 11, 5) + timedelta(hours=rng.randint(0, 36 * 24))
    promised = promised.replace(minute=0, second=0)
    orders[oid] = {
        "order_id": oid,
        "promised": promised,
        "value_cents": rng.randint(500, 8000) * 100 + rng.choice([0, 50]),
        "contracted_cents": rng.randint(40, 400) * 100 + rng.choice([0, 25, 75]),
        "tier": "Enterprise" if rng.random() < 0.35 else "Standard",
        "carrier": rng.choice(CARRIERS),
        "status": "Cancelled" if oid in cancelled else "Active",
        "scenario": scenario[oid],
    }

# ---------- tracking events: build from each order's story ----------

events = []  # (order_id, status, datetime)


def add(oid, status, when):
    events.append((oid, status, when))


for oid, o in orders.items():
    p, sc = o["promised"], o["scenario"]
    picked = p - timedelta(hours=rng.randint(70, 100))
    transit = picked + timedelta(hours=rng.randint(10, 24))
    if sc in ("on_time", "conflict"):
        delivered = p - timedelta(hours=rng.randint(2, 30))
        add(oid, "PickedUp", picked)
        add(oid, "InTransit", transit)
        add(oid, "OutForDelivery", delivered - 4 * H)
        add(oid, "Delivered", delivered)
        if sc == "conflict":  # contradiction: still moving after "Delivered"
            add(oid, "InTransit", delivered + timedelta(hours=rng.randint(5, 20)))
    elif sc == "late_delivered":
        delivered = p + timedelta(hours=rng.randint(6, 72))
        add(oid, "PickedUp", picked)
        add(oid, "InTransit", transit)
        add(oid, "Delayed", p - 2 * H)
        add(oid, "OutForDelivery", delivered - 4 * H)
        add(oid, "Delivered", delivered)
    elif sc == "late_undelivered":  # past promise, still moving, last update fresh
        add(oid, "PickedUp", picked)
        add(oid, "InTransit", transit)
        add(oid, "Delayed", SEED_NOW - timedelta(hours=rng.randint(4, 30)))
    elif sc == "stalled":  # last update 50-140 hours ago, still in transit
        add(oid, "PickedUp", SEED_NOW - timedelta(hours=rng.randint(150, 190)))
        add(oid, "InTransit", SEED_NOW - timedelta(hours=rng.randint(50, 140)))
    elif sc == "in_flight":  # healthy, still on its way
        add(oid, "PickedUp", SEED_NOW - timedelta(hours=rng.randint(40, 60)))
        add(oid, "InTransit", SEED_NOW - timedelta(hours=rng.randint(2, 30)))
    elif sc == "cancelled":
        add(oid, "PickedUp", picked)

# One cancelled order still shows Delivered: a contradiction for Part B.
cancelled_but_delivered = sorted(cancelled)[0]
add(cancelled_but_delivered, "Delivered", orders[cancelled_but_delivered]["promised"] - 5 * H)

# Orphan events: orders that do not exist in the ERP.
orphan_event_orders = [f"ORD-9{100 + i}" for i in range(8)]
for oid in orphan_event_orders:
    add(oid, rng.choice(["InTransit", "Delayed", "Delivered"]),
        SEED_NOW - timedelta(hours=rng.randint(10, 400)))

# Give every event an ID, then decide ARRIVAL order: event time plus a random delay.
# Same-order events can swap places, which gives "events out of order".
tracking_rows = []
for n, (oid, status, when) in enumerate(sorted(events, key=lambda e: e[2]), start=1):
    tracking_rows.append({"event_id": f"EVT-{n:05d}", "order_id": oid,
                          "status": status, "when": when})
arrival = sorted(tracking_rows, key=lambda r: r["when"] + timedelta(hours=rng.uniform(0, 72)))

tracking_json = [{"event_id": r["event_id"], "order_id": r["order_id"], "status": r["status"],
                  "timestamp": fmt_date(r["when"], allow_epoch=True)} for r in arrival]
unique_events = len(tracking_json)

out_of_order_orders = set()
seen_latest = {}
for r in arrival:
    if r["order_id"] in seen_latest and r["when"] < seen_latest[r["order_id"]]:
        out_of_order_orders.add(r["order_id"])
    seen_latest[r["order_id"]] = max(seen_latest.get(r["order_id"], r["when"]), r["when"])

# Faults appended at the END, after their originals ("first one wins").
dup_events = rng.sample(tracking_json, 8)
tracking_json += [dict(e) for e in dup_events]  # exact duplicate webhooks
victim = dict(rng.choice(tracking_json[:unique_events]))
conflicting_event_id = victim["event_id"]
victim["status"] = "Delayed" if victim["status"] != "Delayed" else "Delivered"
tracking_json.append(victim)  # same event_id, different content

bad_events = [
    ({"event_id": "", "order_id": "ORD-1005", "status": "InTransit", "timestamp": "2026-11-20 10:00:00"},
     "missing_id"),
    ({"event_id": "EVT-BAD01", "order_id": "ORD-1006", "status": "Teleported", "timestamp": "2026-11-21 10:00:00"},
     "unknown_status"),
    ({"event_id": "EVT-BAD02", "order_id": "ORD-1007", "status": "Delivered", "timestamp": "sometime last week"},
     "bad_date"),
    ({"event_id": "EVT-BAD03", "order_id": "", "status": "InTransit", "timestamp": "2026-11-22 09:00:00"},
     "missing_order_id"),
]
tracking_json += [b for b, _ in bad_events]

# ---------- invoices ----------

invoices = []  # dicts, in load order
inv_n = [5000]


def new_inv_id():
    inv_n[0] += 1
    return f"INV-{inv_n[0]}"


def inv_row(oid, carrier, kind, cents, currency, when, style=None):
    return {"invoice_id": new_inv_id(), "order_id": oid, "carrier": carrier, "type": kind,
            "amount": money(cents, currency, style), "invoice_date": fmt_date(when),
            "_cents": cents, "_currency": currency}


not_invoiced = set(rng.sample(active, 3))
overcharged = set(rng.sample([o for o in active if o not in not_invoiced], 8))
overcharge_pct = {}
for oid in order_ids:
    o = orders[oid]
    if oid in not_invoiced:
        continue
    cents = o["contracted_cents"]
    if oid in overcharged:
        pct = rng.randint(12, 40)
        overcharge_pct[oid] = pct
        cents = round(cents * (100 + pct) / 100)
    else:  # normal: within 0.3% (rounding noise, currency conversion)
        cents = round(cents * (1 + rng.uniform(-0.003, 0.003)))
    currency = rng.choices(["USD", "EUR", "GBP"], weights=[6, 2, 2])[0]
    when = max(o["promised"], datetime(2026, 11, 8)) + timedelta(hours=rng.randint(24, 120))
    invoices.append(inv_row(oid, o["carrier"], "charge", cents, currency, min(when, SEED_NOW)))

# Customer refund claims on some late deliveries.
late_orders = [o for o in active if scenario[o] == "late_delivered"]
refund_orders = rng.sample(late_orders, 6)
for oid in refund_orders:
    o = orders[oid]
    pct = 15 if o["tier"] == "Enterprise" else 10
    invoices.append(inv_row(oid, o["carrier"], "refund_claim", o["value_cents"] * pct // 100,
                            "USD", o["promised"] + timedelta(hours=100)))

# Bills for CANCELLED orders already came with the charge rows above (cancelled orders are invoiced).
# Duplicate invoices: a second invoice id for the same shipment.
dup_shipment_orders = rng.sample([o for o in active if o not in not_invoiced and o not in overcharged], 4)
for oid in dup_shipment_orders:
    first = next(i for i in invoices if i["order_id"] == oid and i["type"] == "charge")
    invoices.append(inv_row(oid, first["carrier"], "charge", first["_cents"], "USD",
                            SEED_NOW - timedelta(hours=rng.randint(10, 90))))

# Orphan invoices: no such order.
orphan_invoice_orders = [f"ORD-9{200 + i}" for i in range(5)]
for oid in orphan_invoice_orders:
    invoices.append(inv_row(oid, rng.choice(CARRIERS), "charge", rng.randint(40, 300) * 100,
                            "USD", SEED_NOW - timedelta(hours=rng.randint(30, 300))))

valid_unique_invoices = len(invoices)

# Faults at the END of the load.
dup_invoice_rows = [dict(r) for r in rng.sample(invoices, 4)]           # exact duplicates
conflict_src = dict(rng.choice(invoices))
conflicting_invoice_id = conflict_src["invoice_id"]
conflict_src["amount"] = money(conflict_src["_cents"] + 5000, "USD", "plain")  # same id, new amount
bad_invoices = [
    ({"invoice_id": "", "order_id": "ORD-1010", "carrier": "FFX", "type": "charge",
      "amount": "120.00", "invoice_date": "2026-12-01 10:00:00"}, "missing_id"),
    ({"invoice_id": "INV-BAD01", "order_id": "ORD-1011", "carrier": "BAR", "type": "charge",
      "amount": "N/A", "invoice_date": "2026-12-01 10:00:00"}, "bad_amount"),
    ({"invoice_id": "INV-BAD02", "order_id": "ORD-1012", "carrier": "NST", "type": "charge",
      "amount": "XYZ 100.00", "invoice_date": "2026-12-01 10:00:00"}, "unknown_currency"),
    ({"invoice_id": "INV-BAD03", "order_id": "ORD-1013", "carrier": "ZPH", "type": "charge",
      "amount": "-50.00", "invoice_date": "2026-12-01 10:00:00"}, "negative_amount"),
    ({"invoice_id": "INV-BAD04", "order_id": "ORD-1014", "carrier": "FFX", "type": "charge",
      "amount": "99.00", "invoice_date": "31st of never"}, "bad_date"),
]
invoice_rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in invoices]
invoice_rows += [{k: v for k, v in r.items() if not k.startswith("_")} for r in dup_invoice_rows]
conflict_row = {k: v for k, v in conflict_src.items() if not k.startswith("_")}
invoice_rows.append(conflict_row)
invoice_rows += [b for b, _ in bad_invoices]
split = 40  # first 40 valid rows go in JSON, the rest in CSV
invoices_json, invoices_csv = invoice_rows[:split], invoice_rows[split:]

# ---------- ERP rows ----------

def erp_row(o, clean_dates=False):
    return {
        "order_id": o["order_id"],
        "promised_at": (o["promised"].strftime("%Y-%m-%d %H:%M:%S") if clean_dates
                        else fmt_date(o["promised"])),
        "order_value": money(o["value_cents"], "USD"),
        "contracted_rate": usd(o["contracted_cents"]),
        "customer_tier": o["tier"],
        "carrier": o["carrier"],
        "status": o["status"],
    }


erp_csv_orders = order_ids[:46]
erp_json_orders = order_ids[46:]
erp_csv = [erp_row(orders[o]) for o in erp_csv_orders]
erp_json = [erp_row(orders[o], clean_dates=True) for o in erp_json_orders]

missing_carrier_orders = rng.sample(erp_csv_orders, 2)
for r in erp_csv:
    if r["order_id"] in missing_carrier_orders:
        r["carrier"] = ""

# Faults at the END of the CSV.
erp_dups = [dict(r) for r in rng.sample(erp_csv, 3)]
erp_csv += erp_dups                                   # exact duplicate rows
conflict_erp = dict(rng.choice(erp_csv[:46]))
conflicting_order_id = conflict_erp["order_id"]
conflict_erp["order_value"] = "99999.00"
erp_csv.append(conflict_erp)                          # same order id, different value
bad_erp = [
    ({"order_id": "", "promised_at": "2026-12-01 10:00:00", "order_value": "500.00",
      "contracted_rate": "50.00", "customer_tier": "Standard", "carrier": "FFX", "status": "Active"},
     "missing_id"),
    ({"order_id": "ORD-BAD1", "promised_at": "32/13/2026 10:00", "order_value": "500.00",
      "contracted_rate": "50.00", "customer_tier": "Standard", "carrier": "BAR", "status": "Active"},
     "bad_date"),
    ({"order_id": "ORD-BAD2", "promised_at": "2026-12-01 10:00:00", "order_value": "TBD",
      "contracted_rate": "50.00", "customer_tier": "Standard", "carrier": "NST", "status": "Active"},
     "bad_amount"),
    ({"order_id": "ORD-BAD3", "promised_at": "2026-12-01 10:00:00", "order_value": "500.00",
      "contracted_rate": "50.00", "customer_tier": "Premium", "carrier": "ZPH", "status": "Active"},
     "bad_tier"),
]
erp_csv += [b for b, _ in bad_erp]

# ---------- write files ----------

OUT.mkdir(exist_ok=True)
with open(OUT / "erp_orders.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(erp_csv[0].keys()))
    w.writeheader()
    w.writerows(erp_csv)
with open(OUT / "invoices.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(invoices_json[0].keys()))
    w.writeheader()
    w.writerows(invoices_csv)
(OUT / "erp_orders.json").write_text(json.dumps(erp_json, indent=1), encoding="utf-8")
(OUT / "tracking_events.json").write_text(json.dumps(tracking_json, indent=1), encoding="utf-8")
(OUT / "invoices.json").write_text(json.dumps(invoices_json, indent=1), encoding="utf-8")


# ---------- manifest: what the loader must do ----------

def quarantined(source, bad, extra):
    rows = [{"source": source, "id": r.get("order_id") or r.get("event_id") or r.get("invoice_id") or None,
             "reason_code": code} for r, code in bad]
    return rows + extra


manifest = {
    "seed_now": SEED_NOW.isoformat(),
    "load_order": ["erp_orders.csv", "erp_orders.json", "tracking_events.json",
                   "invoices.json", "invoices.csv"],
    "rules": {
        "duplicate": "same id and identical content as a loaded row: counted as duplicate, not inserted",
        "conflicting_duplicate": "same id but different content: first row wins, later row quarantined",
        "orphans": "load normally (no foreign key); Part B raises them",
        "missing_carrier": "load with NULL carrier",
        "reason_codes": "loader reasons start with '<reason_code>:'",
        "timestamps": "no zone means UTC; slash dates are day/month (all seed slash dates have day > 12)",
    },
    "expected": {
        "erp": {"rows_read": len(erp_csv) + len(erp_json), "inserted": N_ORDERS,
                "duplicate": len(erp_dups), "quarantined": len(bad_erp) + 1},
        "tracking": {"rows_read": len(tracking_json), "inserted": unique_events,
                     "duplicate": len(dup_events), "quarantined": len(bad_events) + 1},
        "invoice": {"rows_read": len(invoice_rows), "inserted": valid_unique_invoices,
                    "duplicate": len(dup_invoice_rows), "quarantined": len(bad_invoices) + 1},
    },
    "quarantine": (
        quarantined("erp", bad_erp, [{"source": "erp", "id": conflicting_order_id,
                                      "reason_code": "conflicting_duplicate"}])
        + quarantined("tracking", bad_events, [{"source": "tracking", "id": conflicting_event_id,
                                                "reason_code": "conflicting_duplicate"}])
        + quarantined("invoice", bad_invoices, [{"source": "invoice", "id": conflicting_invoice_id,
                                                 "reason_code": "conflicting_duplicate"}])),
    "faults": {
        "missing_carrier_orders": sorted(missing_carrier_orders),
        "orphan_event_orders": orphan_event_orders,
        "orphan_invoice_orders": orphan_invoice_orders,
        "orders_with_out_of_order_events": len(out_of_order_orders),
        "duplicate_webhook_event_ids": sorted(e["event_id"] for e in dup_events),
    },
    "planted_for_part_b": {
        "scenarios": {s: sorted(o for o in orders if orders[o]["scenario"] == s)
                      for s in sorted(set(plan) | {"cancelled"})},
        "cancelled_but_delivered": cancelled_but_delivered,
        "overcharged_orders_pct_over_contract": overcharge_pct,
        "duplicate_shipment_invoices_for_orders": sorted(dup_shipment_orders),
        "orders_with_no_invoice": sorted(not_invoiced),
        "refund_claim_orders": sorted(refund_orders),
    },
}
for source, e in manifest["expected"].items():
    assert e["rows_read"] == e["inserted"] + e["duplicate"] + e["quarantined"], source
(OUT / "seed_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

print("orders   valid:", N_ORDERS, " rows read:", manifest["expected"]["erp"]["rows_read"])
print("events   valid:", unique_events, " rows read:", manifest["expected"]["tracking"]["rows_read"])
print("invoices valid:", valid_unique_invoices, " rows read:", manifest["expected"]["invoice"]["rows_read"])
