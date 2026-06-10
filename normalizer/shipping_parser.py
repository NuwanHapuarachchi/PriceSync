import re

SHIPPING_PATTERN = re.compile(
    r"shipping[^$]{0,40}\$([0-9]+(?:\.[0-9]{2})?)|"
    r"\$([0-9]+(?:\.[0-9]{2})?)[^$]{0,20}shipping",
    re.IGNORECASE,
)


def parse_shipping_cost(html: str) -> float | None:
    if "free shipping" in html.lower():
        return 0.0
    match = SHIPPING_PATTERN.search(html)
    if not match:
        return None
    value = match.group(1) or match.group(2)
    return float(value) if value else None
