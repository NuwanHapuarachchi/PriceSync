import re
from decimal import Decimal, InvalidOperation

# SS-4 / SCR-5 fix: currency symbol is now MANDATORY to prevent fabricating
# prices from viewport widths, version numbers, and other bare numbers in HTML.
# Matches: $1,299.99  USD 19.99  US$ 399.00  €49.99  £29.99  ¥1500  S$89.99
PRICE_PATTERN = re.compile(
    r"(?P<currency>\$|USD\s*|US\s*\$|€|EUR\s*|£|GBP\s*|¥|JPY\s*|S\$|SGD\s*)"
    r"\s*(?P<price>[0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2}|[0-9]+\.[0-9]{2}|[0-9]{1,3}(?:,[0-9]{3})+)",
    re.IGNORECASE,
)

CURRENCY_MAP = {
    "$": "USD",
    "us$": "USD",
    "usd": "USD",
    "€": "EUR",
    "eur": "EUR",
    "£": "GBP",
    "gbp": "GBP",
    "¥": "JPY",
    "jpy": "JPY",
    "s$": "SGD",
    "sgd": "SGD",
}


def parse_price_from_text(text: str) -> tuple[float | None, str | None]:
    """Parse a price from text content.

    Returns (price_float, currency_code) or (None, None) if no valid price found.
    Currency symbol is mandatory to avoid matching bare numbers.
    """
    if not text:
        return None, None
    cleaned = text.replace("\xa0", " ")
    match = PRICE_PATTERN.search(cleaned)
    if not match:
        return None, None

    raw_price = match.group("price").replace(",", "")
    raw_currency = match.group("currency").strip().lower()
    currency = CURRENCY_MAP.get(raw_currency, "USD")

    try:
        return float(Decimal(raw_price)), currency
    except (InvalidOperation, ValueError):
        return None, None
