"""Newegg price extractor.

Fixes SCR-10:
- Handles list/@graph JSON-LD payloads (prevents AttributeError)
- Moves try/except inside loop so one bad script doesn't abort scanning
- Adds AttributeError to except clause
- Fixes price-current regex for Newegg's actual <strong>$</strong>599<sup>.99</sup> structure
"""

import json
import re

from extractors.generic import extract as generic_extract

PRICE_SELECTORS = [
    re.compile(r'"finalPrice"\s*:\s*([0-9.]+)'),
    # Updated regex for Newegg's actual markup: <strong>$</strong>599<sup>.99</sup>
    re.compile(
        r'class="price-current"[^>]*>.*?'
        r'(?:<strong>\$</strong>)?'
        r'\$?\s*([0-9,]+)'
        r'(?:<sup>)?\.([0-9]{2})',
        re.DOTALL,
    ),
]


def _extract_from_json_ld(html: str, data: dict) -> dict | None:
    """Try to extract price from JSON-LD structured data."""
    for script in re.findall(
        r'<script[^>]*type=\"application/ld\+json\"[^>]*>(.*?)</script>', html, re.DOTALL
    ):
        try:
            payload = json.loads(script)

            # Handle @graph wrapper (list of entities)
            if isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict) and item.get("offers"):
                        payload = item
                        break
                else:
                    continue
            elif isinstance(payload, dict) and "@graph" in payload:
                graph = payload["@graph"]
                if isinstance(graph, list):
                    for item in graph:
                        if isinstance(item, dict) and item.get("offers"):
                            payload = item
                            break
                    else:
                        continue

            if not isinstance(payload, dict):
                continue

            offers = payload.get("offers")
            if offers is None:
                continue

            if isinstance(offers, list):
                offers = offers[0] if offers else {}

            if not isinstance(offers, dict):
                continue

            price = offers.get("price")
            if price:
                data["price"] = float(price)
                data["currency"] = offers.get("priceCurrency", "USD")
                return data
        except (json.JSONDecodeError, TypeError, ValueError, AttributeError, IndexError):
            # Continue to next script tag instead of aborting
            continue
    return None


def extract(html: str) -> dict:
    # Try direct regex patterns first
    for pattern in PRICE_SELECTORS:
        match = pattern.search(html)
        if match:
            try:
                groups = match.groups()
                if len(groups) == 2:
                    # dollars + cents from separate groups
                    price = float(f"{groups[0].replace(',', '')}.{groups[1]}")
                else:
                    price = float(groups[0].replace(",", ""))
                data = generic_extract(html)
                data["price"] = price
                data["currency"] = "USD"
                return data
            except (ValueError, IndexError):
                continue

    # Try JSON-LD extraction
    data = generic_extract(html)
    result = _extract_from_json_ld(html, data)
    if result:
        return result

    return data
