"""The demo "dirty feed": make a messy batch in code, and handle renamed columns.

The loader itself is not changed. It reads columns by name, so a renamed OPTIONAL column
(carrier, contracted_rate) would load as blank without a word. adapt() runs before it:
a known other name is mapped, and anything else stops the whole file with a reason.
"""
import random
from datetime import timedelta, timezone

from api.reconcile import read_as_of

COLUMNS = {
    "erp": ["order_id", "promised_at", "order_value", "contracted_rate", "customer_tier", "carrier", "status"],
    "tracking": ["event_id", "order_id", "status", "timestamp"],
    "invoice": ["invoice_id", "order_id", "carrier", "type", "amount", "invoice_date"],
}

# Other names we accept, on purpose a short list. Anything not here is rejected, never guessed.
ALIASES = {
    "erp": {"promise_date": "promised_at"},
    "tracking": {"event_time": "timestamp"},
    "invoice": {"invoice_amount": "amount"},
}


def adapt(source, rows):
    """Returns (rows, note, problem). `note` says what was mapped; `problem` is set when the
    file cannot be read safely, and then every row in it must be quarantined."""
    found = sorted({k for r in rows for k in r})
    aliases = {old: new for old, new in ALIASES[source].items() if old in found}
    clash = [f"{old!r} and {new!r}" for old, new in aliases.items() if new in found]
    renamed = [{aliases.get(k, k): v for k, v in r.items()} for r in rows]
    have = {aliases.get(k, k) for k in found}
    unknown = sorted(have - set(COLUMNS[source]))
    missing = sorted(set(COLUMNS[source]) - have)
    note = ", ".join(f"column {old!r} mapped to {new!r}" for old, new in aliases.items())
    if clash:
        return rows, "", f"both {', '.join(clash)} are present"
    if unknown or missing:
        parts = []
        if unknown:
            parts.append(f"unknown column {', '.join(map(repr, unknown))}")
        if missing:
            parts.append(f"missing column {', '.join(map(repr, missing))}")
        return rows, "", "; ".join(parts) + f" (expected: {', '.join(COLUMNS[source])})"
    return renamed, note, None


def make_batch(n, as_of=None):
    """Batch number n -> [(source, file_name, rows)]. The same n always gives the same rows;
    different n never reuses an id. Times are set around the as-of date."""
    now = (as_of or read_as_of()).astimezone(timezone.utc)
    rng = random.Random(n)

    def at(hours):
        return now + timedelta(hours=hours)

    def iso(hours):
        return f"{at(hours):%Y-%m-%d %H:%M:%S}"

    def month(hours):
        return f"{at(hours):%b %d, %Y %H:%M}"

    def epoch(hours):
        return int(at(hours).timestamp())

    late, delivered, stalled, bad = (f"ORD-F{n}{i:02d}" for i in (1, 2, 3, 4))
    rate = rng.randint(200, 390)  # contracted shipping rate, whole dollars

    def order(order_id, promised, value, tier, carrier, promised_column="promised_at"):
        return {"order_id": order_id, promised_column: promised, "order_value": value,
                "contracted_rate": f"{rate}.00", "customer_tier": tier, "carrier": carrier, "status": "Active"}

    renamed = [
        order(late, iso(-48), f"{rng.randint(3000, 6000)}.00", "Enterprise", "FFX", "promise_date"),
        order(delivered, iso(-72), f"${rng.randint(1, 4)},{rng.randint(100, 999)}.50", "Standard", "BAR",
              "promise_date"),
        order(stalled, iso(48), f"{rng.randint(800, 2000)}.00", "Standard", "NST", "promise_date"),
        order(bad, "31/31/2026 10:00", "500.00", "Standard", "ZPH", "promise_date"),
    ]
    unknown = [order(f"ORD-F{n}{i:02d}", iso(-24), "900.00", "Standard", "FFX", "deliver_by") for i in (51, 52)]

    def event(k, order_id, status, when):
        return {"event_id": f"EVT-F{n}-{k:03d}", "order_id": order_id, "status": status, "timestamp": when}

    events = [
        event(1, late, "PickedUp", iso(-100)),
        event(2, late, "InTransit", epoch(-10)),
        event(3, delivered, "Delivered", month(-50)),  # arrives before its own PickedUp
        event(4, delivered, "PickedUp", iso(-120)),
        event(5, stalled, "PickedUp", iso(-80)),
        event(6, stalled, "InTransit", month(-60)),
        event(3, delivered, "Delivered", month(-50)),  # the same webhook again
        event(7, late, "Teleported", iso(-5)),
        event(8, f"ORD-F{n}99", "InTransit", iso(-30)),  # no such order
    ]

    def invoice(k, order_id, carrier, amount):
        return {"invoice_id": f"INV-F{n}{k:02d}", "order_id": order_id, "carrier": carrier,
                "type": "charge", "amount": amount, "invoice_date": iso(-20 + k)}

    invoices = [
        invoice(1, late, "FFX", f"EUR {rate + 90}.00"),        # well above the contracted rate
        invoice(2, delivered, "BAR", f"{rate}.00"),            # fine
        invoice(3, delivered, "BAR", f"{rate}.00"),            # billed twice
        invoice(4, f"ORD-F{n}98", "NST", f"GBP {rng.randint(60, 140)}.00"),  # no such order
        invoice(5, stalled, "NST", "N/A"),
    ]

    return [("erp", f"feed{n}_erp_renamed.csv", renamed),
            ("erp", f"feed{n}_erp_unknown.csv", unknown),
            ("tracking", f"feed{n}_tracking.json", events),
            ("invoice", f"feed{n}_invoices.csv", invoices)]
