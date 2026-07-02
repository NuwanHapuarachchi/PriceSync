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

# Main product price rendered in the ".price-current" element. Newegg has shipped
# two different inner markups over time and we must match both:
#   old: <strong>$</strong>1,599<sup>.99</sup>   (dollar sign inside <strong>)
#   new: $<strong>145</strong><sup>.99</sup>     (dollar sign before <strong>, digits inside)
# The dedicated element is preferred over the raw "finalPrice" app-state value
# because product pages embed recommendation/accessory modules whose finalPrice
# appears first in the HTML, so a bare "finalPrice" search grabs the wrong item.
PRICE_CURRENT_RE = re.compile(
    r'class="price-current[^"]*"[^>]*>'
    r'(?:\s*<span[^>]*>\s*</span>)?'          # optional empty price-current-label span
    r'(?:\s*<strong>\s*\$\s*</strong>)?'      # old markup: <strong>$</strong>
    r'\s*\$?\s*'                              # new markup: bare $ before the number
    r'(?:<strong>)?\s*([0-9,]+)\s*(?:</strong>)?'  # integer part (optionally in <strong>)
    r'\s*<sup>\s*\.?\s*([0-9]{2})',           # cents in <sup>
    re.DOTALL,
)

# Last-resort app-state value. Imprecise on pages with recommendation modules
# (matches the first finalPrice, which may be an accessory), so it only runs
# after the dedicated price element and JSON-LD offers have been tried.
FINAL_PRICE_RE = re.compile(r'"finalPrice"\s*:\s*([0-9.]+)')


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
    # 1. Dedicated ".price-current" element — the canonical main-product price.
    match = PRICE_CURRENT_RE.search(html)
    if match:
        try:
            price = float(f"{match.group(1).replace(',', '')}.{match.group(2)}")
            data = generic_extract(html)
            data["price"] = price
            data["currency"] = "USD"
            return data
        except (ValueError, IndexError):
            pass

    # 2. JSON-LD structured offers.
    data = generic_extract(html)
    result = _extract_from_json_ld(html, data)
    if result:
        return result

    # 3. Last-resort "finalPrice" app-state value (see FINAL_PRICE_RE note).
    match = FINAL_PRICE_RE.search(html)
    if match:
        try:
            data["price"] = float(match.group(1))
            data["currency"] = "USD"
            return data
        except ValueError:
            pass

    return data
