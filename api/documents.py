"""Part C: write docs/root-causes.md and docs/emails.md from the database. No LLM.

    python -m api.documents     (reconciles, fills the templates, checks the figures, then writes)

Fixed sentences with gaps. Every ID, date and dollar figure in a gap is read from the database.
The reply windows are in the 'Assumptions' section of README.md.
"""
from datetime import timedelta, timezone

from api.db import get_connection
from api.figure_check import DOCS, check_dates, check_figures
from api.reconcile import _readme_value, read_as_of, reconcile
from api.report import usd


def day(ts):
    ts = ts.astimezone(timezone.utc)  # the database returns times in its session's zone
    return f"{ts.day} {ts:%b %Y}"


def when(ts):
    return f"{day(ts)} {ts.astimezone(timezone.utc):%H:%M} UTC"


def hours(delta):
    n = int(delta.total_seconds() // 3600)
    if n == 0:
        return "less than 1 hour"
    return f"{n} hour" if n == 1 else f"{n} hours"


def read_working_days(name) -> int:
    return int(_readme_value(rf"^- {name}:\s*(\d+) working days", f"- {name}: N working days").group(1))


# ---------- reading ----------

def fetch_dicts(conn, sql, *params):
    cur = conn.execute(sql, params)
    names = [d.name for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def top_exceptions(conn, reason=None, exception_type=None, limit=1):
    """Single exceptions with the most money at risk, biggest first."""
    return fetch_dicts(conn, """
        SELECT exception_type, reason, order_id, invoice_id, carrier, counted_cents, as_of FROM exceptions
        WHERE counted_cents > 0 AND (%s::text IS NULL OR reason = %s) AND (%s::text IS NULL OR exception_type = %s)
        ORDER BY counted_cents DESC, order_id, invoice_id LIMIT %s""",
        reason, reason, exception_type, exception_type, limit)


def load_order(conn, order_id):
    """One order with its events (by event time) and invoices."""
    found = fetch_dicts(conn, "SELECT * FROM orders WHERE order_id = %s", order_id)
    if not found:
        raise ValueError(f"{order_id} is not in the ERP; there is no template for orphan records")
    order = found[0]
    order["events"] = fetch_dicts(conn, "SELECT status, event_ts FROM tracking_events WHERE order_id = %s "
                                        "ORDER BY event_ts, seq", order_id)
    order["invoices"] = fetch_dicts(conn, "SELECT invoice_id, kind, carrier, amount_cents, invoiced_at FROM invoices "
                                          "WHERE order_id = %s ORDER BY invoiced_at, invoice_id", order_id)
    return order


def delivered_at(order):
    return next((e["event_ts"] for e in order["events"] if e["status"] == "Delivered"), None)


# ---------- root causes ----------

def longest_silence(order, as_of):
    """The two neighbouring points (name, time) with the longest gap between them, or None."""
    points = [(e["status"], e["event_ts"]) for e in order["events"]]
    if not delivered_at(order):  # the silence since the last event counts too
        points.append(("the report date", as_of))
    if len(points) < 2:
        return None
    return max(zip(points, points[1:]), key=lambda p: p[1][1] - p[0][1])


def sla_cause(order, as_of):
    """What went wrong, from the timestamps only."""
    promised, events = order["promised_at"], order["events"]
    done = delivered_at(order)
    lines = []
    if done:
        lines.append(f"The shipment arrived {hours(done - promised)} late.")
    else:
        lines.append(f"The shipment has not arrived. It is {hours(as_of - promised)} late.")
    silence = longest_silence(order, as_of)
    if silence:
        a, b = silence
        lines.append(f"The longest silence was {hours(b[1] - a[1])}, between {a[0]} and {b[0]}.")
    delay = next((e for e in events if e["status"] == "Delayed"), None)
    if delay:
        gap = promised - delay["event_ts"]
        side = "before" if gap > timedelta(0) else "after"
        lines.append(f"The carrier first reported a delay {hours(abs(gap))} {side} the promised time.")
    lines.append("The records do not say why the shipment was slow.")
    return " ".join(lines)


def root_cause(exception, order):
    as_of = exception["as_of"]
    if exception["exception_type"] != "sla_breach":
        # Only SLA breaches reach the top 3 today. Fail loudly if the data changes.
        raise ValueError(f"no root cause template for {exception['reason']}")

    out = [f"## {order['order_id']}: {'late delivery' if delivered_at(order) else 'late, not delivered'}, "
           f"penalty {usd(exception['counted_cents'])}", "",
           f"**What happened.** {sla_cause(order, as_of)}", "",
           f"- Carrier: {order['carrier'] or 'Unassigned'}",
           f"- Customer tier: {order['tier']}",
           f"- Promised: {when(order['promised_at'])}"]
    out += [f"- Carrier event, {e['status']}: {when(e['event_ts'])}"
            for e in order["events"] if e["status"] != "Delivered"]
    done = delivered_at(order)
    out.append(f"- Delivery time: {when(done)}" if done else f"- Delivery time: not delivered as of {when(as_of)}")

    contracted = order["contracted_rate_cents"]
    out.append(f"- Contracted amount: {usd(contracted)}" if contracted is not None else "- Contracted amount: none on record")
    charges = [i for i in order["invoices"] if i["kind"] == "charge"]
    out += [f"- Invoiced: {i['invoice_id']} for {usd(i['amount_cents'])}" for i in charges]
    if not charges:
        out.append("- Invoiced: nothing yet")
    for i in order["invoices"]:
        if i["kind"] == "refund_claim":
            out.append(f"- Refund claim: {i['invoice_id']} for {usd(i['amount_cents'])}, dated {day(i['invoiced_at'])}. "
                       "The report does not use refund claims yet.")
    out.append(f"- Order value: {usd(order['order_value_cents'])}")
    out.append(f"- Penalty: {usd(exception['counted_cents'])}. The penalty rate is an assumption to confirm.")
    return "\n".join(out)


def root_causes_doc(conn):
    top = top_exceptions(conn, limit=3)
    as_of = top[0]["as_of"]
    intro = (f"# Root causes: the top 3 exceptions\n\n"
             f"These are the three single exceptions with the most money at risk, as of {when(as_of)}. "
             f"Written by `python -m api.documents`. Do not edit by hand.\n")
    return "\n\n".join([intro.rstrip()] + [root_cause(e, load_order(conn, e["order_id"])) for e in top]) + "\n"


# ---------- root causes for the web page ----------
# The same facts as root-causes.md, as fields instead of text. Every figure is formatted here;
# the page only places them. Positions on the timeline are percentages of the shown time span.

def root_cause_view(rank, exception, order):
    if exception["exception_type"] != "sla_breach":
        raise ValueError(f"no root cause template for {exception['reason']}")
    as_of, promised = exception["as_of"], order["promised_at"]
    done = delivered_at(order)
    end = done or as_of

    points = [(e["status"], e["event_ts"], "delivered" if e["status"] == "Delivered" else "event")
              for e in order["events"]]
    points.append(("Promised", promised, "promised"))
    if not done:
        points.append(("Report date", as_of, "as_of"))
    start, stop = min(p[1] for p in points), max(p[1] for p in points)
    span = (stop - start).total_seconds() or 1

    def pos(ts):
        return round(100 * (ts - start).total_seconds() / span, 2)

    marks = sorted(({"label": label, "at": when(ts), "pos": pos(ts), "kind": kind} for label, ts, kind in points),
                   key=lambda m: m["pos"])
    silence = longest_silence(order, as_of)

    facts = [{"label": "Promised", "value": when(promised)},
             {"label": "Delivered", "value": when(done) if done else "Not delivered",
              "note": None if done else f"As of {when(as_of)}"}]
    contracted = order["contracted_rate_cents"]
    facts.append({"label": "Contracted amount",
                  "value": usd(contracted) if contracted is not None else "None on record"})
    charges = [i for i in order["invoices"] if i["kind"] == "charge"]
    facts += [{"label": "Invoiced", "value": usd(i["amount_cents"]), "note": i["invoice_id"]} for i in charges]
    if not charges:
        facts.append({"label": "Invoiced", "value": "Nothing yet"})
    facts += [{"label": "Refund claim", "value": usd(i["amount_cents"]),
               "note": f"{i['invoice_id']}, dated {day(i['invoiced_at'])}. The report does not use refund claims yet."}
              for i in order["invoices"] if i["kind"] == "refund_claim"]
    facts.append({"label": "Order value", "value": usd(order["order_value_cents"])})

    return {
        "rank": rank,
        "order_id": order["order_id"],
        "delivered": bool(done),
        "headline": "Late delivery" if done else "Late, not delivered",
        "penalty": usd(exception["counted_cents"]),
        "late_by": hours(end - promised),
        "carrier": order["carrier"] or "Unassigned",
        "tier": order["tier"],
        "story": sla_cause(order, as_of),
        "timeline": {
            "marks": marks,
            "late": {"from": pos(promised), "to": pos(end)},
            "silence": silence and {"from": pos(silence[0][1]), "to": pos(silence[1][1]),
                                    "label": f"{hours(silence[1][1] - silence[0][1])} silent",
                                    "between": f"{silence[0][0]} to {silence[1][0]}"},
        },
        "facts": facts,
    }


def root_causes_view(conn):
    """The top 3 exceptions for the web page, or None before the report is built."""
    top = top_exceptions(conn, limit=3)
    if not top:
        return None
    return {
        "as_of": when(top[0]["as_of"]),
        "total": usd(sum(e["counted_cents"] for e in top)),
        "causes": [root_cause_view(n, e, load_order(conn, e["order_id"])) for n, e in enumerate(top, 1)],
    }


# ---------- emails ----------

def carrier_email(exception, order, reply_days):
    if exception["reason"] != "billed_cancelled":
        # The only dispute we have today. Fail loudly if the data changes.
        raise ValueError(f"no dispute template for {exception['reason']}")
    invoice = next(i for i in order["invoices"] if i["invoice_id"] == exception["invoice_id"])
    if not invoice["carrier"]:
        raise ValueError(f"{invoice['invoice_id']} has no carrier, so there is nobody to send the dispute to")
    pickup = next((e for e in order["events"] if e["status"] == "PickedUp"), None)
    seen = []
    if pickup:
        seen.append(f"a pickup on {day(pickup['event_ts'])}")
    seen.append(f"delivery on {day(delivered_at(order))}" if delivered_at(order) else "no delivery")
    return "\n".join([
        f"## Carrier dispute notice: {order['order_id']}", "",
        f"**Subject:** Dispute of invoice {invoice['invoice_id']} for order {order['order_id']}", "",
        f"Hello {invoice['carrier']} billing team,", "",
        f"We dispute invoice {invoice['invoice_id']} for {usd(invoice['amount_cents'])}. "
        f"Our records show order {order['order_id']} as cancelled. "
        f"The tracking records show {' and '.join(seen)}. "
        f"Please send a credit note, or proof that the charge is due, within {reply_days} working days of this email. "
        f"If we have not heard from you by then, we will follow up the next working day.", "",
        "Regards,  ", "SwiftShip Logistics"])


def customer_email(exception, order, update_days):
    done = delivered_at(order)
    return "\n".join([
        f"## Customer update: {order['order_id']}", "",
        f"**Subject:** Your order {order['order_id']} arrived late", "",
        "Hello,", "",
        f"We are sorry that order {order['order_id']} arrived {hours(done - order['promised_at'])} late. "
        f"It was promised for {when(order['promised_at'])} and was delivered on {when(done)}. "
        f"We will send you an update, including whether a credit applies, within {update_days} working days.", "",
        "Regards,  ", "SwiftShip Logistics"])


def emails_doc(conn):
    dispute = top_exceptions(conn, exception_type="billing_overcharge")[0]
    late = top_exceptions(conn, reason="late_delivered")[0]
    intro = (f"Do not send the dispute email until the ERP status of {dispute['order_id']} is confirmed.\n\n"
             "# Emails\n\nDrafts, not sent. Written by `python -m api.documents`. Do not edit by hand.")
    return "\n\n".join([
        intro,
        carrier_email(dispute, load_order(conn, dispute["order_id"]), read_working_days("Carrier reply window")),
        customer_email(late, load_order(conn, late["order_id"]), read_working_days("Customer update window")),
    ]) + "\n"


# ---------- write ----------

def build_documents(conn):
    """{file name: text}. Raises FigureError on a wrong ID or dollar figure, or a future date in an email."""
    docs = {"root-causes.md": root_causes_doc(conn), "emails.md": emails_doc(conn)}
    for text in docs.values():
        check_figures(conn, text)
    check_dates(docs["emails.md"], read_as_of().date())
    return docs


def main():
    with get_connection() as conn:
        reconcile(conn, read_as_of())
        docs = build_documents(conn)  # checked before anything is written
    for name, text in docs.items():
        (DOCS / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote docs/{name} (figure check passed)")


if __name__ == "__main__":
    main()
