"""Part C tests: the documents come from the database, and the figure check catches a wrong one."""
import re
from datetime import date, datetime, timedelta, timezone

import pytest

from api import figure_check
from api.documents import build_documents, carrier_email, hours, sla_cause, when
from api.figure_check import DOCS, FigureError, check_dates, check_figures
from api.reconcile import read_as_of, reconcile
from tests.test_loader_db import conn, load_everything  # noqa: F401  (conn is a pytest fixture)


@pytest.fixture()
def docs(conn):
    load_everything(conn)
    reconcile(conn)
    return build_documents(conn)


def test_committed_files_match_the_database(conn, docs):
    for name, text in docs.items():
        on_disk = (DOCS / name).read_text(encoding="utf-8")
        assert on_disk == text, f"docs/{name} is out of date: run python -m api.documents"
        check_figures(conn, on_disk)
    check_dates((DOCS / "emails.md").read_text(encoding="utf-8"), read_as_of().date())


def test_each_email_has_a_subject_a_greeting_and_3_to_5_sentences(docs):
    emails = re.split(r"^## ", docs["emails.md"], flags=re.M)[1:]
    assert len(emails) == 2
    for email in emails:
        _, subject, greeting, body = [p for p in email.split("\n\n") if p][:4]
        assert subject.startswith("**Subject:** ")
        assert greeting.startswith("Hello")
        assert 3 <= len(re.findall(r"\.(?=\s|$)", body)) <= 5


def break_once(conn, document, old, new):
    """Change one thing, then expect the check to fail and name it."""
    assert old in document
    with pytest.raises(FigureError) as caught:
        check_figures(conn, document.replace(old, new, 1))
    return str(caught.value)


def test_one_wrong_dollar_figure_is_caught(conn, docs):
    # The invoice is $322.28. One cent more must fail.
    message = break_once(conn, docs["emails.md"], "$322.28", "$322.29")
    assert "$322.29" in message and "ORD-1052" in message


def test_a_real_figure_in_the_wrong_place_is_caught(conn, docs):
    # $322.75 is in the database (the contracted rate of ORD-1052) but it is not what INV-5049 billed.
    assert "INV-5049 for $322.75" in break_once(conn, docs["emails.md"], "$322.28", "$322.75")


def test_wrong_ids_are_caught(conn, docs):
    title = "notice: ORD-1052"
    assert "exactly one order" in break_once(conn, docs["emails.md"], title, "notice: ORD-1051")
    # The warning above the first heading must name an order that has a section.
    assert "ORD-1051 is above the first heading" in break_once(conn, docs["emails.md"], "ORD-1052", "ORD-1051")
    assert "INV-5048 is not an invoice of ORD-1052" in break_once(conn, docs["emails.md"], "INV-5049", "INV-5048")
    with pytest.raises(FigureError, match="not in the orders table"):
        check_figures(conn, docs["emails.md"].replace("ORD-1052", "ORD-7777"))


def test_a_figure_with_no_label_is_caught(conn, docs):
    message = break_once(conn, docs["emails.md"], "Hello,", "Hello, you get $50.00.")
    assert "$50.00 has no label" in message


def test_an_empty_document_does_not_pass(conn, docs):
    with pytest.raises(FigureError, match="no '## ' sections"):
        check_figures(conn, "# Emails\n")


# ---------- dates in the emails ----------

@pytest.mark.parametrize("broken", [
    "22 Dec 2026",   # after the as-of date
    "2026-12-16",    # one day after it
    "22 Dec",        # no year, so it cannot be checked
    "December 22",
    "22/12/2026",
    "31 Nov 2026",   # no such day
])
def test_a_broken_date_is_caught(docs, broken):
    assert "30 Nov 2026" in docs["emails.md"]
    with pytest.raises(FigureError, match=re.escape(f"'{broken}'")):
        check_dates(docs["emails.md"].replace("30 Nov 2026", broken), read_as_of().date())


def test_the_as_of_date_itself_and_relative_phrases_pass():
    check_dates("Seen on 15 Dec 2026. Reply within 5 working days of this email.", read_as_of().date())


def test_email_deadlines_are_relative(docs):
    emails = docs["emails.md"]
    assert "within 5 working days of this email" in emails
    assert "within 3 working days" in emails
    assert "reviewing the delay" not in emails
    assert emails.startswith("Do not send the dispute email until the ERP status of ORD-1052 is confirmed.\n")


# ---------- holes found in review (no database needed) ----------

FACTS = {"order value": 56_625_000, "contracted amount": 32_275, "penalty": 56_500,
         "invoices": {"INV-5049": 32_228}, "events": set()}


@pytest.fixture()
def one_order(monkeypatch):
    monkeypatch.setattr(figure_check, "order_facts",
                        lambda conn, order_id: FACTS if order_id == "ORD-1052" else None)


@pytest.mark.parametrize("wrong", [
    "We owe 999.00 USD.", "We owe 999.00 dollars.", "We owe €999.", "We owe $.50.", "penalty $565.00k",
    "Also ord-9999.", "Also INV-5049-X.",
])
def test_money_and_ids_written_another_way_are_caught(one_order, wrong):
    with pytest.raises(FigureError):
        check_figures(None, f"## ORD-1052\n{wrong}")


def test_a_right_figure_still_passes(one_order):
    check_figures(None, "## ORD-1052\nPenalty $565.00. We dispute INV-5049 for $322.28, then wait.")


@pytest.mark.parametrize("later", ["22-Dec-2026", "22 DEC 2026", "22 dec 2026", "2026/12/22", "22/12", "Dec-22"])
def test_a_later_date_written_another_way_is_caught(later):
    with pytest.raises(FigureError):
        check_dates(f"Reply by {later}.", date(2026, 12, 15))


def at(h):
    return datetime(2026, 12, 10, tzinfo=timezone.utc) + timedelta(hours=h)


def test_under_an_hour_is_not_printed_as_zero_hours():
    assert hours(timedelta(minutes=30)) == "less than 1 hour"


def test_silence_since_the_last_event_counts_when_not_delivered():
    order = {"promised_at": at(10), "events": [{"status": "PickedUp", "event_ts": at(0)},
                                               {"status": "InTransit", "event_ts": at(2)}]}
    assert "longest silence was 70 hours, between InTransit and the report date" in sla_cause(order, at(72))


def test_times_print_in_utc_whatever_the_database_session_zone():
    ist = timezone(timedelta(hours=5, minutes=30))
    assert when(datetime(2026, 12, 11, 4, 30, tzinfo=ist)) == "10 Dec 2026 23:00 UTC"


def test_the_dispute_goes_to_the_carrier_that_sent_the_invoice():
    invoice = {"invoice_id": "INV-1", "amount_cents": 100, "carrier": "FFX"}
    order = {"order_id": "ORD-1", "carrier": "BAR", "events": [], "invoices": [invoice]}
    exception = {"reason": "billed_cancelled", "invoice_id": "INV-1", "carrier": "BAR"}
    assert "Hello FFX billing team," in carrier_email(exception, order, 5)
