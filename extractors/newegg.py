import json
import re

from extractors.generic import extract as generic_extract

PRICE_SELECTORS = [
    re.compile(r'"finalPrice"\s*:\s*([0-9.]+)'),
    re.compile(r'class="price-current"[^>]*>.*?<strong>\$</strong>([0-9.,]+)', re.DOTALL),
]


def extract(html: str) -> dict:
    for pattern in PRICE_SELECTORS:
        match = pattern.search(html)
        if match:
            try:
                price = float(match.group(1).replace(",", ""))
                data = generic_extract(html)
                data["price"] = price
                data["currency"] = "USD"
                return data
            except ValueError:
                continue

    try:
        for script in re.findall(r"<script[^>]*type=\"application/ld\+json\"[^>]*>(.*?)</script>", html, re.DOTALL):
            payload = json.loads(script)
            offers = payload.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            price = offers.get("price")
            if price:
                data = generic_extract(html)
                data["price"] = float(price)
                data["currency"] = offers.get("priceCurrency", "USD")
                return data
    except (json.JSONDecodeError, TypeError, ValueError):
        pass

    return generic_extract(html)
