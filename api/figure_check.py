"""Figure check: every ID and dollar figure in the root causes and emails must match the database.

    python -m api.figure_check        (checks docs/root-causes.md and docs/emails.md)

A document is split at its "## " headings. Each section is about exactly one order, so a figure
must match THAT order, not just exist somewhere in the database. A dollar figure must also sit
right after a label that says what it is:

    order value $X    contracted amount $X    penalty $X    INV-1234 for $X

Anything else fails: an unlabelled figure, a wrong value, an unknown ID, another order's invoice.
Dates and hour counts are NOT checked.
"""
import re
from decimal import Decimal
from pathlib import Path

from api.db import get_connection

DOCS = Path(__file__).resolve().parent.parent / "docs"

ID = re.compile(r"\b(?:ORD|INV|EVT)-\w+")
MONEY = re.compile(r"(?:\$|\b(?:USD|EUR|GBP)\b)\s*\d[\d,]*(?:\.\d+)?")
LABELLED = re.compile(r"\b(order value|contracted amount|penalty|INV-\w+ for)(?: is|:| of)? (\$\d[\d,]*(?:\.\d+)?)", re.I)


class FigureError(ValueError):
    pass


def to_cents(text) -> Decimal:
    """'$1,234.50' -> 123450. Kept exact, so $1.005 does not round into a match."""
    return Decimal(text.lstrip("$").replace(",", "")) * 100


def order_facts(conn, order_id):
    """What the database says about one order, or None if it is not in the ERP."""
    order = conn.execute("SELECT order_value_cents, contracted_rate_cents FROM orders WHERE order_id = %s",
                         (order_id,)).fetchone()
    if order is None:
        return None
    penalty = conn.execute("SELECT counted_cents FROM exceptions WHERE order_id = %s AND exception_type = 'sla_breach'",
                           (order_id,)).fetchone()
    invoices = dict(conn.execute("SELECT invoice_id, amount_cents FROM invoices WHERE order_id = %s", (order_id,)).fetchall())
    events = {r[0] for r in conn.execute("SELECT event_id FROM tracking_events WHERE order_id = %s", (order_id,))}
    return {"order value": order[0], "contracted amount": order[1],
            "penalty": penalty[0] if penalty else None, "invoices": invoices, "events": events}


def check_section(conn, title, body) -> list:
    """Problems found in one section. An empty list means everything matched."""
    text = f"{title}\n{body}"
    order_ids = sorted({i for i in ID.findall(text) if i.startswith("ORD-")})
    if len(order_ids) != 1:
        return [f"[{title}] must be about exactly one order, found {order_ids}"]
    order_id = order_ids[0]
    facts = order_facts(conn, order_id)
    if facts is None:
        return [f"[{title}] {order_id} is not in the orders table"]

    problems = []
    for other in sorted(set(ID.findall(text))):
        if other.startswith("INV-") and other not in facts["invoices"]:
            problems.append(f"[{title}] {other} is not an invoice of {order_id}")
        if other.startswith("EVT-") and other not in facts["events"]:
            problems.append(f"[{title}] {other} is not a tracking event of {order_id}")

    labelled = list(LABELLED.finditer(text))
    covered = {m.start(2) for m in labelled}
    for m in MONEY.finditer(text):
        if m.start() not in covered:
            problems.append(f"[{title}] {m.group()} has no label, so it cannot be checked")
    for m in labelled:
        label, figure = m.group(1), m.group(2)
        if label.lower().endswith(" for"):
            expected = facts["invoices"].get(label.split()[0].upper())
        else:
            expected = facts[label.lower()]
        if expected is None:
            problems.append(f"[{title}] '{label} {figure}': the database has no such figure for {order_id}")
        elif to_cents(figure) != expected:
            problems.append(f"[{title}] '{label} {figure}' is wrong for {order_id}: the database says {expected} cents")
    return problems


def check_figures(conn, document) -> int:
    """Raise FigureError listing every problem. Returns the number of sections checked."""
    intro, *sections = re.split(r"^## ", document, flags=re.M)
    problems = []
    if ID.search(intro) or MONEY.search(intro):
        problems.append("IDs and dollar figures must be under a '## ' heading")
    if not sections:
        problems.append("no '## ' sections to check")
    for section in sections:
        title, _, body = section.partition("\n")
        problems += check_section(conn, title.strip(), body)
    if problems:
        raise FigureError("figure check failed:\n" + "\n".join(problems))
    return len(sections)


def main():
    with get_connection() as conn:
        for name in ("root-causes.md", "emails.md"):
            n = check_figures(conn, (DOCS / name).read_text(encoding="utf-8"))
            print(f"{name}: {n} sections, every ID and dollar figure matches the database")


if __name__ == "__main__":
    main()
