"""Price normalizer — FX conversion and landed cost calculation.

Fixes CORR-3: unknown currency returns None instead of silently treating as USD at 1.0.
"""

import logging
from decimal import Decimal

logger = logging.getLogger(__name__)

# MVP: static FX table; production would use a rates API
FX_TO_USD = {
    "USD": Decimal("1"),
    "GBP": Decimal("1.27"),
    "EUR": Decimal("1.08"),
    "SGD": Decimal("0.74"),
    "JPY": Decimal("0.0067"),  # Added for multi-currency support
}


def normalize_price(price: float | Decimal | None, currency: str | None) -> Decimal | None:
    if price is None:
        return None
    cur = (currency or "USD").upper()
    rate = FX_TO_USD.get(cur)
    if rate is None:
        # CORR-3 fix: unknown currency → return None instead of defaulting to 1.0
        logger.warning("Unknown currency '%s' — cannot normalize price %.4f to USD", cur, price)
        return None
    return (Decimal(str(price)) * rate).quantize(Decimal("0.0001"))


def compute_total_landed(price_usd: Decimal | None, shipping: float | Decimal | None) -> Decimal | None:
    if price_usd is None:
        return None
    ship = Decimal(str(shipping or 0))
    return (price_usd + ship).quantize(Decimal("0.0001"))
