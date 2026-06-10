import re
from decimal import Decimal, InvalidOperation


PRICE_PATTERN = re.compile(
    r"(?:\$|USD\s*|US\s*\$)?\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})?|[0-9]+\.[0-9]{2})",
    re.IGNORECASE,
)


def parse_price_from_text(text: str) -> tuple[float | None, str | None]:
    if not text:
        return None, None
    match = PRICE_PATTERN.search(text.replace("\xa0", " "))
    if not match:
        return None, None
    raw = match.group(1).replace(",", "")
    try:
        return float(Decimal(raw)), "USD"
    except (InvalidOperation, ValueError):
        return None, None
