import re

from extractors.generic import extract as generic_extract

BESTBUY_PRICE = re.compile(r'class="priceView-customer-price[^"]*"[^>]*>\s*\$([0-9.,]+)')


def extract(html: str) -> dict:
    data = generic_extract(html)
    match = BESTBUY_PRICE.search(html)
    if match:
        try:
            data["price"] = float(match.group(1).replace(",", ""))
            data["currency"] = "USD"
        except ValueError:
            pass
    return data
