"""Quantity-price break handling.

Distributor sites (Mouser, DigiKey-style) publish a price *per quantity break*
(e.g. 1 -> $0.10, 10 -> $0.082, 100 -> $0.057) instead of one flat price. Blindly
taking "the first price found" or "the lowest price on the page" reports the
bulk-quantity price as if it were the unit price, which makes cross-site price
comparisons wrong. These helpers pick the qty=1 (or lowest available quantity)
price as the canonical, comparable value, while keeping the full break table
for display/audit.
"""

import re

from selectolax.parser import HTMLParser

from normalizer.price_parser import parse_price_from_text

_QTY_RE = re.compile(r"^(?:qty\.?\s*)?([0-9][0-9,]*)\s*\+?$", re.IGNORECASE)


def _offer_quantity(offer: dict, get_ci) -> float | None:
    """Extract the eligible/minimum quantity for a schema.org Offer, if present."""
    for key in ("eligibleQuantity", "eligibleTransactionVolume"):
        node = get_ci(offer, key)
        if isinstance(node, dict):
            for qkey in ("value", "minValue"):
                v = get_ci(node, qkey)
                if v is not None:
                    try:
                        return float(v)
                    except (TypeError, ValueError):
                        continue
        elif node is not None:
            try:
                return float(node)
            except (TypeError, ValueError):
                continue

    spec = get_ci(offer, "priceSpecification")
    specs = spec if isinstance(spec, list) else [spec] if isinstance(spec, dict) else []
    for s in specs:
        node = get_ci(s, "eligibleQuantity")
        if isinstance(node, dict):
            for qkey in ("value", "minValue"):
                v = get_ci(node, qkey)
                if v is not None:
                    try:
                        return float(v)
                    except (TypeError, ValueError):
                        continue
    return None


def pick_unit_offer(
    offers_with_price: list[tuple[dict, float, str | None]], get_ci
) -> tuple[int, list[dict]] | None:
    """Pick the lowest-quantity offer among several priced schema.org offers.

    `offers_with_price` is a list of (offer_dict, price, currency) tuples that
    already resolved to a price. Returns (index_of_canonical_offer, sorted_breaks)
    or None if none of the offers carry quantity info — callers should fall back
    to their existing single-offer heuristic in that case (e.g. a plain
    AggregateOffer lowPrice/highPrice range, which isn't a quantity break at all).
    """
    breaks = []
    for idx, (offer, price, currency) in enumerate(offers_with_price):
        qty = _offer_quantity(offer, get_ci)
        if qty is not None:
            breaks.append({"quantity": qty, "price": price, "currency": currency, "_idx": idx})

    if not breaks:
        return None

    breaks.sort(key=lambda b: b["quantity"])
    canonical_idx = breaks[0]["_idx"]
    for b in breaks:
        del b["_idx"]
    return canonical_idx, breaks


def parse_html_price_break_table(html: str) -> list[dict] | None:
    """Parse a visible quantity/unit-price break table from raw HTML.

    Looks for table rows where one cell is a bare quantity ("1+", "10", "Qty 100")
    and another cell in the same row holds a currency-tagged price. This is a
    fallback for sites that render price breaks only in markup, without
    schema.org structured data (e.g. electronics distributor pricing tables).

    Returns breaks sorted by ascending quantity, or None if no break table found.
    """
    try:
        tree = HTMLParser(html)
    except Exception:
        return None

    breaks: list[dict] = []
    for row in tree.css("tr"):
        cells = row.css("td, th")
        if len(cells) < 2:
            continue
        qty: float | None = None
        price: float | None = None
        currency: str | None = None
        for cell in cells:
            text = cell.text(strip=True)
            if not text:
                continue
            if qty is None:
                m = _QTY_RE.match(text)
                if m:
                    try:
                        qty = float(m.group(1).replace(",", ""))
                        continue
                    except ValueError:
                        pass
            if price is None:
                p, c = parse_price_from_text(text)
                if p is not None:
                    price, currency = p, c
        if qty is not None and price is not None:
            breaks.append({"quantity": qty, "price": price, "currency": currency})

    if not breaks:
        return None
    breaks.sort(key=lambda b: b["quantity"])
    return breaks
