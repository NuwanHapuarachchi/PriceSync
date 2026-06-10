import re

from extractors.generic import extract as generic_extract

AMAZON_PRICE = re.compile(r'class="a-price-whole"[^>]*>([0-9,]+)')


def extract(html: str) -> dict:
    match = AMAZON_PRICE.search(html)
    data = generic_extract(html)
    if match:
        try:
            data["price"] = float(match.group(1).replace(",", ""))
            data["currency"] = "USD"
        except ValueError:
            pass
    return data
