"""Generic price/stock/shipping extractor.

Fixes SCR-5 (partial): extracts from visible text via selectolax rather than raw HTML,
reducing false matches from <head> content, script blocks, and metadata.
"""

from selectolax.parser import HTMLParser

from normalizer.price_parser import parse_price_from_text
from normalizer.shipping_parser import parse_shipping_cost
from normalizer.stock_parser import parse_stock_status


def _extract_visible_text(html: str) -> str:
    """Extract visible text content from HTML, excluding scripts, styles, and head."""
    try:
        tree = HTMLParser(html)
        # Remove non-visible elements
        for tag in tree.css("script, style, noscript, head, meta, link"):
            tag.decompose()
        return tree.text(separator=" ", strip=True)
    except Exception:
        # Fallback to raw HTML if selectolax fails
        return html


def extract(html: str) -> dict:
    # Use visible text for price/stock/shipping extraction
    # This prevents matching viewport widths, version numbers, etc. from <head>
    visible_text = _extract_visible_text(html)
    price, currency = parse_price_from_text(visible_text)
    return {
        "price": price,
        "currency": currency,
        "stock_status": parse_stock_status(visible_text),
        "shipping_cost": parse_shipping_cost(visible_text),
    }
