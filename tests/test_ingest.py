"""Tests for the decision layer of the loader (no database needed)."""
import json
from pathlib import Path

import pytest

from api.ingest import SOURCES, classify, read_rows

DATA = Path(__file__).resolve().parent.parent / "data"
MANIFEST = json.loads((DATA / "seed_manifest.json").read_text())
FILES = {"erp": ["erp_orders.csv", "erp_orders.json"], "tracking": ["tracking_events.json"],
         "invoice": ["invoices.json", "invoices.csv"]}


def load_all(source_name, existing):
    """Mimic loading every file of a source, in order. Returns counts and the reasons."""
    source = SOURCES[source_name]
    read = inserted = duplicate = 0
    reasons = []
    for name in FILES[source_name]:
        rows = read_rows(DATA / name)
        result = classify(rows, source, existing)
        for clean in result.inserts:
            existing[clean[source.key]] = tuple(clean[f] for f in source.compare)
        read += len(rows)
        inserted += len(result.inserts)
        duplicate += result.duplicates
        reasons += [reason for _, reason in result.quarantined]
    return {"rows_read": read, "inserted": inserted, "duplicate": duplicate, "quarantined": len(reasons)}, reasons


@pytest.mark.parametrize("source", FILES)
def test_first_load_matches_manifest(source):
    counts, reasons = load_all(source, {})
    assert counts == MANIFEST["expected"][source]
    # nothing disappears
    assert counts["rows_read"] == counts["inserted"] + counts["duplicate"] + counts["quarantined"]
    # every quarantine reason starts with the planted reason code
    planted = sorted(q["reason_code"] for q in MANIFEST["quarantine"] if q["source"] == source)
    assert sorted(r.split(":")[0] for r in reasons) == planted


@pytest.mark.parametrize("source", FILES)
def test_second_load_inserts_nothing(source):
    existing = {}
    first, _ = load_all(source, existing)
    second, reasons = load_all(source, existing)   # same batch again, database now has the rows
    assert second["inserted"] == 0
    assert second["rows_read"] == first["rows_read"]
    assert second["duplicate"] + second["quarantined"] == second["rows_read"]
    # Bad rows are quarantined again with the same reasons (the table de-duplicates them).
    assert second["quarantined"] == first["quarantined"]


def test_orphans_are_loaded_not_quarantined():
    existing = {}
    load_all("tracking", existing)
    assert any(k for k in existing if existing[k][0].startswith("ORD-9"))


def test_conflicting_duplicate_keeps_the_first_row():
    source = SOURCES["tracking"]
    rows = [{"event_id": "E1", "order_id": "O1", "status": "InTransit", "timestamp": "2026-11-20 10:00:00"},
            {"event_id": "E1", "order_id": "O1", "status": "Delivered", "timestamp": "2026-11-20 10:00:00"}]
    result = classify(rows, source, {})
    assert [c["status"] for c in result.inserts] == ["InTransit"]
    assert result.quarantined[0][1].startswith("conflicting_duplicate:")


def test_same_event_in_a_different_date_format_is_a_duplicate():
    source = SOURCES["tracking"]
    rows = [{"event_id": "E1", "order_id": "O1", "status": "InTransit", "timestamp": "2026-11-20 10:00:00"},
            {"event_id": "E1", "order_id": "O1", "status": "InTransit", "timestamp": "2026-11-20T10:00:00Z"}]
    result = classify(rows, source, {})
    assert len(result.inserts) == 1 and result.duplicates == 1 and not result.quarantined


def test_missing_columns_quarantine_instead_of_crashing():
    """An ERP file with a renamed column must not crash the load."""
    source = SOURCES["erp"]
    rows = [{"order_id": "O1", "due_date": "2026-12-01 10:00:00", "order_value": "5.00",
             "customer_tier": "Standard", "carrier": "FFX", "status": "Active"}]
    result = classify(rows, source, {})
    assert not result.inserts and result.quarantined[0][1].startswith("bad_date:")


def test_non_object_record_is_quarantined():
    result = classify(["just a string", None], SOURCES["tracking"], {})
    assert len(result.quarantined) == 2 and all(r.startswith("bad_record:") for _, r in result.quarantined)
