"""Tests for the diagnosis: the grounding check, the fallback and the template.
No test calls Gemini: the call is replaced, or urlopen is.
"""
import io
import json
import logging
import urllib.error

import pytest

from api import dashboard as D
from api import diagnosis as G
from tests.test_dashboard import conn, needs_db  # noqa: F401  (conn is a fixture)

# The shape dashboard.exception_detail() returns, for one duplicate invoice.
DETAIL = {
    "order_id": "ORD-1044", "type_label": "Billing overcharge", "carrier": "FFX", "tier": "Standard",
    "detail": "INV-5099 is a second charge; first is INV-5041",
    "rule": "The order already has an earlier charge, so this one is treated as a duplicate.",
    "money_basis": "The whole second invoice.", "fix": "Reject duplicate invoices",
    "at_risk": "$1,354.25", "value_exposed": "$1,354.25",
    "erp": {"fields": [{"label": "Order ID", "value": "ORD-1044"},
                       {"label": "Promised", "value": "2026-11-24 08:00 UTC"}]},
    "tracking": {"events": [{"status": "Delivered", "time": "2026-11-23 17:30 UTC", "mismatch": False}]},
    "invoice": {"invoices": [
        {"invoice_id": "INV-5041", "kind": "charge", "carrier": "FFX", "amount": "$354.25",
         "date": "2026-11-29 05:00 UTC"},
        {"invoice_id": "INV-5099", "kind": "charge", "carrier": "FFX", "amount": "$1,354.25",
         "date": "2026-11-30 05:00 UTC"}]},
}
RECORD = G.source_record(DETAIL)
GROUNDED = ("Order ORD-1044 has 2 invoices: INV-5099 was raised on 30 Nov 2026 after INV-5041. "
            "$1,354.25 is at risk. Reject the duplicate invoice.")


def test_accepts_a_grounded_text():
    assert G.grounding_problems(GROUNDED, RECORD) == []
    assert G.grounding_problems("ORD-1044 may be a duplicate.", RECORD) == []  # not "44 May"


@pytest.mark.parametrize("text, kind", [
    ("INV-9999 is a duplicate.", "ID"),
    ("Order ORD-2000 was billed twice.", "ID"),
    ("Shipment TRK48213 is affected.", "ID"),
    ("$999.00 is at risk.", "dollar figure"),
    ("$1,354.20 is at risk.", "dollar figure"),     # near, but not the figure
    ("$354.25k is at risk.", "dollar figure"),
    ("EUR 354.25 is at risk.", "dollar figure"),
    ("That is $354 in total.", "dollar figure"),
    ("It was billed on 1 Dec 2026.", "date"),
    ("It was billed on 2026-11-28.", "date"),
    ("It was billed on November 29.", "date"),      # no year, so it cannot be checked
    ("It arrived at 09:15.", "time"),
    ("There are 3 invoices.", "number"),
    ("There are three invoices.", "number"),
    ("It is 33 hours late.", "number"),
    ("The difference is 1000.", "number"),
])
def test_rejects_what_the_record_does_not_say(text, kind):
    problems = G.grounding_problems(text, RECORD)
    assert problems and problems[0].startswith(kind), problems


def test_digits_from_a_date_or_id_do_not_ground_a_count():
    for text in ("There are 30 invoices.", "There are 1044 invoices.", "It is 24 hours late."):
        assert G.grounding_problems(text, RECORD), text


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.delenv("LLM_MODEL", raising=False)


def test_grounded_answer_is_shown_as_llm(key):
    seen = []
    out = G.diagnose(DETAIL, ask=lambda record, k, model: seen.append(model) or GROUNDED)
    assert out == {"source": "LLM", "text": GROUNDED}
    assert seen == [G.DEFAULT_MODEL]


@pytest.mark.parametrize("error", [
    TimeoutError(), urllib.error.URLError("no network"), ValueError("status incomplete"),
    urllib.error.HTTPError(G.URL, 429, "Too Many Requests", {}, None),
])
def test_api_error_falls_back_to_the_template(key, caplog, error):
    def fail(*args):
        raise error

    with caplog.at_level(logging.WARNING):
        out = G.diagnose(DETAIL, ask=fail)
    assert out == {"source": "Template", "text": G.template(RECORD)}
    assert "Gemini call failed" in caplog.text and type(error).__name__ in caplog.text


def test_ungrounded_answer_falls_back_and_logs_the_check(key, caplog):
    with caplog.at_level(logging.WARNING):
        out = G.diagnose(DETAIL, ask=lambda *a: "INV-9999 is a duplicate.")
    assert out["source"] == "Template"
    assert "grounding check failed: ID 'INV-9999'" in caplog.text


def test_no_key_uses_the_template_without_calling(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def called(*args):
        raise AssertionError("the model was called without a key")

    assert G.diagnose(DETAIL, ask=called)["source"] == "Template"


def test_the_key_is_never_logged(key, caplog):
    def fail(record, k, model):
        raise ValueError(f"Invalid header value {k}")

    with caplog.at_level(logging.DEBUG):
        G.diagnose(DETAIL, ask=fail)
    assert "test-key-not-real" not in caplog.text


def test_template_text():
    assert G.template(RECORD) == (
        "What happened: ORD-1044, INV-5099 is a second charge; first is INV-5041. "
        "Figures: $1,354.25 at risk, $1,354.25 value exposed. Next step: Reject duplicate invoices.")
    assert G.grounding_problems(G.template(RECORD), RECORD) == []


# ---------- the HTTP call, with urlopen replaced ----------

def _reply(monkeypatch, body):
    sent = []

    def fake(request, timeout):
        sent.append((request, timeout))
        return io.BytesIO(json.dumps(body).encode())

    monkeypatch.setattr(G.urllib.request, "urlopen", fake)
    return sent


def test_reads_the_model_output_step(monkeypatch):
    sent = _reply(monkeypatch, {"status": "completed", "steps": [
        {"type": "thought", "signature": "x"},
        {"type": "model_output", "content": [{"type": "text", "text": "All good."}]}]})
    assert G.ask_gemini(RECORD, "test-key-not-real", "some-model") == "All good."
    request, timeout = sent[0]
    body = json.loads(request.data)
    assert request.full_url == G.URL and timeout == G.TIMEOUT_SECONDS
    assert body["model"] == "some-model" and body["store"] is False
    assert "test-key-not-real" not in request.full_url and "test-key-not-real" not in request.data.decode()


@pytest.mark.parametrize("body", [
    {"status": "incomplete", "steps": [{"type": "model_output", "content": [{"type": "text", "text": "Half"}]}]},
    {"status": "completed", "steps": [{"type": "thought"}]},
])
def test_an_unfinished_or_empty_answer_is_an_error(monkeypatch, body):
    _reply(monkeypatch, body)
    with pytest.raises(ValueError):
        G.ask_gemini(RECORD, "k", "m")


# ---------- the real exceptions ----------

@needs_db
def test_every_template_is_grounded_in_its_own_record(conn):  # noqa: F811
    queue = D.work_queue(conn)
    assert queue
    for row in queue:
        record = G.source_record(D.exception_detail(conn, row["id"]))
        assert G.grounding_problems(G.template(record), record) == [], row
