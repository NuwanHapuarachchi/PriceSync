"""BestBuy price extractor.

Fixes SCR-10: adds JSON-LD extraction as primary method (more reliable than
regex against BestBuy's frequently-changing markup), keeps regex as fallback.
"""

import json
import re

from extractors.generic import extract as generic_extract

# Legacy regex — kept as fallback
BESTBUY_PRICE = re.compile(r'class="priceView-customer-price[^"]*"[^>]*>\s*\$([0-9.,]+)')

# Modern BestBuy also uses JSON-LD and data attributes
BESTBUY_DATA_PRICE = re.compile(r'data-testid="customer-price"[^>]*>\s*\$([0-9.,]+)')


def _extract_json_ld_price(html: str) -> float | None:
    """Try to extract price from JSON-LD structured data."""
    for script in re.findall(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.DOTALL
    ):
        try:
            payload = json.loads(script)
            if isinstance(payload, list):
                payload = payload[0] if payload else {}
            if not isinstance(payload, dict):
                continue
            offers = payload.get("offers")
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            if isinstance(offers, dict):
                price = offers.get("price")
                if price:
                    return float(price)
        except (json.JSONDecodeError, TypeError, ValueError, AttributeError):
            continue
    return None


def extract(html: str) -> dict:
    data = generic_extract(html)

    # Try JSON-LD first (most reliable)
    json_price = _extract_json_ld_price(html)
    if json_price is not None:
        data["price"] = json_price
        data["currency"] = "USD"
        return data

    # Try data-testid pattern (modern BestBuy)
    match = BESTBUY_DATA_PRICE.search(html)
    if match:
        try:
            data["price"] = float(match.group(1).replace(",", ""))
            data["currency"] = "USD"
            return data
        except ValueError:
            pass

    # Legacy regex fallback
    match = BESTBUY_PRICE.search(html)
    if match:
        try:
            data["price"] = float(match.group(1).replace(",", ""))
            data["currency"] = "USD"
        except ValueError:
            pass

    return data
