import re

OUT_PATTERNS = [
    r"out of stock",
    r"sold out",
    r"unavailable",
    r"notify me",
]
LOW_PATTERNS = [
    r"only \d+ left",
    r"low stock",
    r"limited stock",
]
IN_PATTERNS = [
    r"in stock",
    r"add to cart",
    r"buy now",
]


def parse_stock_status(html: str) -> str | None:
    text = html.lower()
    if any(re.search(p, text) for p in OUT_PATTERNS):
        return "out_of_stock"
    if any(re.search(p, text) for p in LOW_PATTERNS):
        return "low_stock"
    if any(re.search(p, text) for p in IN_PATTERNS):
        return "in_stock"
    return None
