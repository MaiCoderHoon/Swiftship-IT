"""Fixed currency rates to USD. ASSUMPTION: the brief gives no rates, so these are fixed
and documented here. Real systems would use the rate on the invoice date."""
from decimal import ROUND_HALF_UP, Decimal

RATES_TO_USD = {
    "USD": Decimal("1.00"),
    "EUR": Decimal("1.10"),
    "GBP": Decimal("1.27"),
}


def to_usd_cents(local_cents: int, currency: str) -> int:
    """Convert cents in `currency` to USD cents, rounding half up."""
    return int((Decimal(local_cents) * RATES_TO_USD[currency]).quantize(Decimal("1"), ROUND_HALF_UP))
