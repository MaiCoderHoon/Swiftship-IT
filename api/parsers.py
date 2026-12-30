"""Field parsers. Each one turns a messy value into a clean one, or raises ParseError.

ParseError text is "<reason_code>: <detail>". That exact text is what goes in the
quarantine table, so the ops team can see why a record was rejected.
"""
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import NamedTuple

from api.fx import RATES_TO_USD, to_usd_cents


class ParseError(Exception):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


# ---------- ids and simple text fields ----------

def parse_id(value, code="missing_id") -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        raise ParseError(code, "value is empty")
    return text


def parse_carrier(value):
    """Missing carrier is allowed: it loads as NULL and shows as "Unassigned"."""
    text = "" if value is None else str(value).strip().upper()
    return text or None


def _choice(value, allowed, code, field):
    text = "" if value is None else str(value).strip()
    for option in allowed:
        if text.lower() == option.lower():
            return option
    raise ParseError(code, f"{field} {text!r} is not one of {sorted(allowed)}")


def parse_tier(value) -> str:
    return _choice(value, ["Enterprise", "Standard"], "bad_tier", "customer_tier")


def parse_order_status(value) -> str:
    return _choice(value, ["Active", "Cancelled"], "bad_status", "status")


def parse_event_status(value) -> str:
    return _choice(value, ["PickedUp", "InTransit", "Delayed", "OutForDelivery", "Delivered"],
                   "unknown_status", "status")


def parse_invoice_kind(value) -> str:
    return _choice(value, ["charge", "refund_claim"], "bad_kind", "type")


# ---------- timestamps ----------

# Text with no time zone is treated as UTC. Slash dates are day/month.
_DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%b %d, %Y %H:%M",
    "%d/%m/%Y %H:%M",
]


def parse_timestamp(value) -> datetime:
    """Return a timezone-aware UTC datetime."""
    if isinstance(value, bool) or value is None:
        raise ParseError("bad_date", f"cannot parse {value!r}")
    if isinstance(value, (int, float)) or (isinstance(value, str) and re.fullmatch(r"\d{9,11}", value.strip())):
        seconds = int(value)
        if not 946684800 <= seconds <= 4102444800:  # year 2000 to 2100
            raise ParseError("bad_date", f"epoch {value!r} is out of range")
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    raise ParseError("bad_date", f"cannot parse {text!r}")


# ---------- money ----------

class Money(NamedTuple):
    currency: str    # original currency, e.g. "EUR"
    local_cents: int  # amount in that currency
    usd_cents: int    # converted with the fixed rate table, rounded half up


_MONEY = re.compile(r"(?:(?P<cur>[A-Za-z]{3})\s+)?(?P<neg>-)?(?P<dollar>\$)?(?P<num>[\d,]+(?:\.\d{1,2})?)")
_GROUPED = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?")


def parse_money(value) -> Money:
    """Accepts '123.45', '$1,234.50', 'EUR 110.20', 'GBP 95.00'. Never uses floats."""
    text = "" if value is None else str(value).strip()
    match = _MONEY.fullmatch(text)
    if not match:
        raise ParseError("bad_amount", f"cannot read an amount from {text!r}")
    currency = (match["cur"] or "USD").upper()
    if match["cur"] and match["dollar"]:
        raise ParseError("bad_amount", f"{text!r} has both a currency code and $")
    if currency not in RATES_TO_USD:
        raise ParseError("unknown_currency", f"currency {currency!r} has no rate (known: {sorted(RATES_TO_USD)})")
    if not _GROUPED.fullmatch(match["num"]):
        raise ParseError("bad_amount", f"{text!r} has misplaced commas")
    if match["neg"]:
        raise ParseError("negative_amount", f"{text!r} is negative")
    local_cents = int((Decimal(match["num"].replace(",", "")) * 100).to_integral_value())
    return Money(currency, local_cents, to_usd_cents(local_cents, currency))
