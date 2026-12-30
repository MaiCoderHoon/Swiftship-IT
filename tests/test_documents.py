"""Part C tests: the documents come from the database, and the figure check catches a wrong one."""
import re

import pytest

from api.documents import build_documents
from api.figure_check import DOCS, FigureError, check_figures
from api.reconcile import reconcile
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
    assert "exactly one order" in break_once(conn, docs["emails.md"], "ORD-1052", "ORD-1051")
    assert "INV-5048 is not an invoice of ORD-1052" in break_once(conn, docs["emails.md"], "INV-5049", "INV-5048")
    with pytest.raises(FigureError, match="not in the orders table"):
        check_figures(conn, docs["emails.md"].replace("ORD-1052", "ORD-7777"))


def test_a_figure_with_no_label_is_caught(conn, docs):
    message = break_once(conn, docs["emails.md"], "Hello,", "Hello, you get $50.00.")
    assert "$50.00 has no label" in message


def test_an_empty_document_does_not_pass(conn, docs):
    with pytest.raises(FigureError, match="no '## ' sections"):
        check_figures(conn, "# Emails\n")
