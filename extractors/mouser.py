import re

from extractors.generic import extract as generic_extract
from extractors.structured import extract as structured_extract
from normalizer.price_breaks import parse_html_price_break_table

_DATA_PRICE_RE = re.compile(r'data-price="([0-9.]+)"')


def extract(html: str) -> dict:
    if "mouser.com" not in html.lower():
        return generic_extract(html)

    # Mouser publishes schema.org offers when present; prefer that over guessing
    # from visible text, since structured_extract already resolves quantity
    # breaks (e.g. eligibleQuantity) to a qty=1 price rather than the cheapest
    # bulk-quantity offer.
    data = structured_extract(html)
    if data.get("price") is None:
        # No structured price. A naive "first currency-tagged number in visible
        # text" search (what generic_extract does) can land on a bulk-quantity
        # row if it happens to render before the qty=1 row, so check the visible
        # price-break table FIRST and prefer its qty=1 row when one exists.
        data = generic_extract(html)
        breaks = parse_html_price_break_table(html)
        if breaks:
            unit = breaks[0]
            data["price"] = unit["price"]
            data["currency"] = unit.get("currency") or data.get("currency") or "USD"
            data["quantity"] = unit["quantity"]
            data["price_breaks"] = breaks

    if data.get("price") is None:
        # Mouser often renders price in data attributes; generic fallback first
        match = _DATA_PRICE_RE.search(html)
        if match:
            data["price"] = float(match.group(1))
            data["currency"] = "USD"
            data.setdefault("quantity", 1)

    return data
