"""Amazon price extractor.

Fixes SCR-10: prefers span.a-offscreen within buybox for accurate price extraction,
captures both dollars and cents, and looks within the buybox region first.
"""

import re

from extractors.generic import extract as generic_extract

# Amazon buybox price patterns — ordered by specificity
# 1. a-offscreen span in the buybox (most reliable)
BUYBOX_OFFSCREEN = re.compile(
    r'id="corePriceDisplay_desktop_feature_div".*?'
    r'class="a-offscreen"[^>]*>\s*\$([0-9,]+\.[0-9]{2})',
    re.DOTALL,
)
# 2. a-offscreen anywhere (fallback for mobile/variant layouts)
ANY_OFFSCREEN = re.compile(
    r'class="a-offscreen"[^>]*>\s*\$([0-9,]+\.[0-9]{2})'
)
# 3. a-price-whole + a-price-fraction (captures dollars and cents)
PRICE_WHOLE_FRAC = re.compile(
    r'class="a-price-whole"[^>]*>([0-9,]+)'
    r'.*?class="a-price-fraction"[^>]*>([0-9]{2})',
    re.DOTALL,
)
# 4. Legacy: a-price-whole only (original pattern, drops cents)
PRICE_WHOLE_ONLY = re.compile(r'class="a-price-whole"[^>]*>([0-9,]+)')


def extract(html: str) -> dict:
    data = generic_extract(html)

    for pattern in [BUYBOX_OFFSCREEN, ANY_OFFSCREEN]:
        match = pattern.search(html)
        if match:
            try:
                data["price"] = float(match.group(1).replace(",", ""))
                data["currency"] = "USD"
                return data
            except ValueError:
                continue

    # Try whole + fraction pattern
    match = PRICE_WHOLE_FRAC.search(html)
    if match:
        try:
            dollars = match.group(1).replace(",", "")
            cents = match.group(2)
            data["price"] = float(f"{dollars}.{cents}")
            data["currency"] = "USD"
            return data
        except ValueError:
            pass

    # Final fallback: whole only
    match = PRICE_WHOLE_ONLY.search(html)
    if match:
        try:
            data["price"] = float(match.group(1).replace(",", ""))
            data["currency"] = "USD"
        except ValueError:
            pass

    return data
