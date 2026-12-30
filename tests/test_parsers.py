import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from api.parsers import (ParseError, parse_carrier, parse_event_status, parse_id, parse_money,
                         parse_tier, parse_timestamp)

DATA = Path(__file__).resolve().parent.parent / "data"


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


@pytest.mark.parametrize("value, expected", [
    ("2026-11-20 10:00:00", utc(2026, 11, 20, 10)),
    ("2026-11-20T10:00:00Z", utc(2026, 11, 20, 10)),
    ("2026-11-20 10:00", utc(2026, 11, 20, 10)),
    ("Nov 20, 2026 10:00", utc(2026, 11, 20, 10)),
    ("20/11/2026 10:00", utc(2026, 11, 20, 10)),   # day/month
    ("03/04/2026 10:00", utc(2026, 4, 3, 10)),     # still day/month
    (1795168800, utc(2026, 11, 20, 10)),
    ("1795168800", utc(2026, 11, 20, 10)),
])
def test_timestamp_good(value, expected):
    assert parse_timestamp(value) == expected


@pytest.mark.parametrize("value", ["sometime last week", "32/13/2026 10:00", "", None, 12, True, "2026-02-30 10:00:00"])
def test_timestamp_bad(value):
    with pytest.raises(ParseError) as err:
        parse_timestamp(value)
    assert err.value.code == "bad_date"


@pytest.mark.parametrize("value, currency, local, usd", [
    ("123.45", "USD", 12345, 12345),
    ("$1,234.50", "USD", 123450, 123450),
    ("  99  ", "USD", 9900, 9900),
    ("EUR 110.20", "EUR", 11020, 12122),   # 11020 * 1.10 = 12122
    ("GBP 95.00", "GBP", 9500, 12065),     # 9500 * 1.27 = 12065
    ("eur 0.05", "EUR", 5, 6),             # 5.5 rounds half up to 6
])
def test_money_good(value, currency, local, usd):
    m = parse_money(value)
    assert (m.currency, m.local_cents, m.usd_cents) == (currency, local, usd)


@pytest.mark.parametrize("value, code", [
    ("N/A", "bad_amount"), ("", "bad_amount"), (None, "bad_amount"), ("TBD", "bad_amount"),
    ("1,23", "bad_amount"), ("12.345", "bad_amount"), ("EUR $5.00", "bad_amount"),
    ("XYZ 100.00", "unknown_currency"),
    ("-50.00", "negative_amount"),
])
def test_money_bad(value, code):
    with pytest.raises(ParseError) as err:
        parse_money(value)
    assert err.value.code == code
    assert str(err.value).startswith(code + ":")   # exact text stored in quarantine


def test_simple_fields():
    assert parse_id("  ORD-1 ") == "ORD-1"
    with pytest.raises(ParseError, match="missing_id"):
        parse_id("")
    assert parse_carrier(" ffx ") == "FFX"
    assert parse_carrier("") is None
    assert parse_tier("enterprise") == "Enterprise"
    assert parse_event_status("intransit") == "InTransit"
    with pytest.raises(ParseError, match="bad_tier"):
        parse_tier("Premium")
    with pytest.raises(ParseError, match="unknown_status"):
        parse_event_status("Teleported")


# ---------- the parsers against the real seed files ----------

def _failures(values, parser):
    codes = []
    for v in values:
        try:
            parser(v)
        except ParseError as e:
            codes.append(e.code)
    return sorted(codes)


def test_seed_files_fail_exactly_where_the_manifest_says():
    manifest = json.loads((DATA / "seed_manifest.json").read_text())
    erp = list(csv.DictReader(open(DATA / "erp_orders.csv"))) + json.loads((DATA / "erp_orders.json").read_text())
    events = json.loads((DATA / "tracking_events.json").read_text())
    invoices = json.loads((DATA / "invoices.json").read_text()) + list(csv.DictReader(open(DATA / "invoices.csv")))

    def planted(source, *codes):
        return sorted(q["reason_code"] for q in manifest["quarantine"]
                      if q["source"] == source and q["reason_code"] in codes)

    assert _failures([r["promised_at"] for r in erp], parse_timestamp) == planted("erp", "bad_date")
    assert _failures([r["order_value"] for r in erp], parse_money) == planted("erp", "bad_amount")
    assert _failures([r["customer_tier"] for r in erp], parse_tier) == planted("erp", "bad_tier")
    assert _failures([e["timestamp"] for e in events], parse_timestamp) == planted("tracking", "bad_date")
    assert _failures([e["status"] for e in events], parse_event_status) == planted("tracking", "unknown_status")
    assert _failures([i["invoice_date"] for i in invoices], parse_timestamp) == planted("invoice", "bad_date")
    assert _failures([i["amount"] for i in invoices], parse_money) == planted(
        "invoice", "bad_amount", "unknown_currency", "negative_amount")
