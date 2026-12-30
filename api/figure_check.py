"""Figure check: every ID and dollar figure in the root causes and emails must match the database.

    python -m api.figure_check        (checks docs/root-causes.md and docs/emails.md)

A document is split at its "## " headings. Each section is about exactly one order, so a figure
must match THAT order, not just exist somewhere in the database. A dollar figure must also sit
right after a label that says what it is:

    order value $X    contracted amount $X    penalty $X    INV-1234 for $X

Anything else fails: an unlabelled figure, a wrong value, an unknown ID, another order's invoice.
The text above the first heading may name an order only if that order has its own section.

Dates are checked in the emails only: each must be written in full and be at or before the as-of date,
so a deadline has to be a relative phrase ("within 3 working days"). Whether a date matches the
database is NOT checked, and neither are hour counts.
"""
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from api.db import get_connection
from api.reconcile import read_as_of

DOCS = Path(__file__).resolve().parent.parent / "docs"

ID = re.compile(r"\b(?:ORD|INV|EVT)-\w+(?:-\w+)*", re.I)
# Money with the currency before or after it.
MONEY = re.compile(r"(?:\$|€|£|\b(?:USD|EUR|GBP)\b)\s*\.?\d[\d,]*(?:\.\d+)?"
                   r"|\b\d[\d,]*(?:\.\d+)?\s*(?:USD|EUR|GBP|dollars?|euros?|pounds?)\b", re.I)
# The lookahead stops "$565.00k" from being read as $565.00.
LABELLED = re.compile(r"\b(order value|contracted amount|penalty|INV-\w+ for)(?: is|:| of)? "
                      r"(\$\d[\d,]*(?:\.\d+)?)(?![\dA-Za-z]|[.,]\d)", re.I)

MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
         r"|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b")
DAY = r"\d{1,2}(?:st|nd|rd|th)?"
# Anything that looks like a date. Only the first two forms can be read; the rest fail.
DATE = re.compile(rf"\b(?:(?P<full>\d{{1,2}} {MONTH} \d{{4}})|(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})"
                  rf"|{DAY}(?: of)?[\s-]+{MONTH}(?:[\s-]+\d{{4}})?|{MONTH}[\s-]+{DAY}(?:, ?\d{{4}})?|{MONTH},?[\s-]+\d{{4}}"
                  rf"|\d{{4}}[/.]\d{{1,2}}[/.]\d{{1,2}}|\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{1,2}}/\d{{1,2}})", re.I)


class FigureError(ValueError):
    pass


def to_cents(text) -> Decimal:
    """'$1,234.50' -> 123450. Kept exact, so $1.005 does not round into a match."""
    return Decimal(text.lstrip("$").replace(",", "")) * 100


def read_date(match):
    """The date a DATE match means, or None if it is not written in a form we accept."""
    try:
        if match["iso"]:
            return datetime.strptime(match["iso"], "%Y-%m-%d").date()
        if match["full"]:
            day, month, year = match["full"].split()
            return datetime.strptime(f"{day} {month[:3]} {year}", "%d %b %Y").date()
    except ValueError:  # e.g. 31 Nov
        pass
    return None


def check_dates(document, as_of):
    """Raise FigureError if a date is after `as_of` (a date) or cannot be read."""
    problems = []
    for m in DATE.finditer(document):
        found = read_date(m)
        if found is None:
            problems.append(f"'{m.group()}' is not a full date, so it cannot be checked")
        elif found > as_of:
            problems.append(f"'{m.group()}' is after the as-of date {as_of}: use a relative phrase")
    if problems:
        raise FigureError("date check failed:\n" + "\n".join(problems))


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
    order_ids = sorted({i for i in ID.findall(text) if i.upper().startswith("ORD-")})
    if len(order_ids) != 1:
        return [f"[{title}] must be about exactly one order, found {order_ids}"]
    order_id = order_ids[0]
    facts = order_facts(conn, order_id)
    if facts is None:
        return [f"[{title}] {order_id} is not in the orders table"]

    problems = []
    for other in sorted(set(ID.findall(text))):
        if other.upper().startswith("INV-") and other not in facts["invoices"]:
            problems.append(f"[{title}] {other} is not an invoice of {order_id}")
        if other.upper().startswith("EVT-") and other not in facts["events"]:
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
    headed = {i for section in sections for i in ID.findall(section) if i.upper().startswith("ORD-")}
    if MONEY.search(intro):
        problems.append("dollar figures must be under a '## ' heading")
    for stray in sorted(set(ID.findall(intro)) - headed):
        problems.append(f"{stray} is above the first heading but has no section of its own")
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
            text = (DOCS / name).read_text(encoding="utf-8")
            n = check_figures(conn, text)
            print(f"{name}: {n} sections, every ID and dollar figure matches the database")
            if name == "emails.md":
                check_dates(text, read_as_of().date())
                print(f"{name}: no date after the as-of date")


if __name__ == "__main__":
    main()
