import re
from decimal import Decimal, InvalidOperation

# SS-4 / SCR-5 fix: currency symbol is now MANDATORY to prevent fabricating
# prices from viewport widths, version numbers, and other bare numbers in HTML.
# Matches: $1,299.99  USD 19.99  US$ 399.00  €49.99  £29.99  ¥1500  S$89.99
# Decimal part allows 2-4 digits (not just 2): electronics/distributor unit
# prices are routinely sub-cent (e.g. $0.0057, $0.082) — a fixed 2-digit decimal
# truncated these to the wrong value (e.g. $0.082 -> $0.08) instead of failing
# to match, silently corrupting the extracted price.
PRICE_PATTERN = re.compile(
    r"(?P<currency>\$|USD\s*|US\s*\$|A\$|AUD\s*|CA\$|CAD\s*|€|EUR\s*|£|GBP\s*|¥|JPY\s*|S\$|SGD\s*)"
    r"\s*(?P<price>[0-9]{1,3}(?:,[0-9]{3})*\.[0-9]{2,4}|[0-9]+\.[0-9]{2,4}|[0-9]{1,3}(?:,[0-9]{3})+)",
    re.IGNORECASE,
)
EU_PREFIX_PATTERN = re.compile(
    r"(?P<currency>€|EUR\s*|£|GBP\s*)"
    r"\s*(?P<price>[0-9]{1,3}(?:(?:[\s\xa0.]|\&nbsp;)[0-9]{3})+,[0-9]{2})",
    re.IGNORECASE,
)
EU_SUFFIX_PATTERN = re.compile(
    r"(?P<price>[0-9]{1,3}(?:(?:[\s\xa0.]|\&nbsp;)[0-9]{3})*(?:,[0-9]{2})?|[0-9]+,[0-9]{2})"
    r"\s*(?P<currency>€|EUR|£|GBP)"
    r"\s*(?P<cents>[0-9]{2})?",
    re.IGNORECASE,
)

CURRENCY_MAP = {
    "$": "USD",
    "us$": "USD",
    "usd": "USD",
    "a$": "AUD",
    "aud": "AUD",
    "ca$": "CAD",
    "cad": "CAD",
    "€": "EUR",
    "eur": "EUR",
    "£": "GBP",
    "gbp": "GBP",
    "¥": "JPY",
    "jpy": "JPY",
    "s$": "SGD",
    "sgd": "SGD",
}


def _normalize_price_number(raw: str, cents: str | None = None) -> str:
    value = raw.replace("\xa0", " ").replace("&nbsp;", " ").strip()
    value = re.sub(r"\s+", "", value)
    if cents and "," not in value and "." not in value:
        value = f"{value}.{cents}"
    elif "," in value and "." in value:
        # 2.239,95 -> 2239.95; 2,239.95 -> 2239.95
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif "," in value:
        value = value.replace(",", ".")
    else:
        value = value.replace(",", "")
    return value


def parse_price_from_text(text: str) -> tuple[float | None, str | None]:
    """Parse a price from text content.

    Returns (price_float, currency_code) or (None, None) if no valid price found.
    Currency symbol is mandatory to avoid matching bare numbers.
    """
    if not text:
        return None, None
    cleaned = text.replace("\xa0", " ")
    match = EU_PREFIX_PATTERN.search(cleaned) or PRICE_PATTERN.search(cleaned)
    if not match:
        match = EU_SUFFIX_PATTERN.search(cleaned)
        if not match:
            return None, None

    raw_price = _normalize_price_number(match.group("price"), match.groupdict().get("cents"))
    raw_currency = match.group("currency").strip().lower()
    currency = CURRENCY_MAP.get(raw_currency, "USD")

    try:
        return float(Decimal(raw_price)), currency
    except (InvalidOperation, ValueError):
        return None, None
