from extractors.generic import extract as generic_extract


def extract(html: str) -> dict:
    data = generic_extract(html)
    if "mouser.com" in html.lower() and data.get("price") is None:
        # Mouser often renders price in data attributes; generic fallback first
        import re

        match = re.search(r'data-price="([0-9.]+)"', html)
        if match:
            data["price"] = float(match.group(1))
            data["currency"] = "USD"
    return data
