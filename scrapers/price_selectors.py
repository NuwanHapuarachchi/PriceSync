"""Per-domain CSS selectors for the visible price element.

After navigation, the scrapers wait (best-effort) for one of these selectors to
appear before snapshotting the DOM. Two problems this solves:

1. Client-rendered prices (Target, and Amazon variant layouts) are populated by
   JS *after* domcontentloaded/networkidle — snapshotting too early captures a
   page with no price, which the extractor then reports as "price extraction
   missing". Waiting for the price node lets the SPA hydrate first.
2. Anti-bot / challenge pages never render a real price node, so the wait simply
   times out and we snapshot whatever is there — the extractor returns None and
   the attempt fails honestly, instead of us guessing a wrong number.

The wait is always best-effort: a timeout is NOT an error, we just proceed. The
selectors are intentionally broad (comma-separated fallbacks) to survive minor
markup churn.
"""

PRICE_WAIT_SELECTORS: dict[str, str] = {
    "amazon.com": "#corePriceDisplay_desktop_feature_div .a-offscreen, #corePrice_feature_div .a-offscreen, .a-price .a-offscreen",
    "target.com": '[data-test="product-price"]',
    "bestbuy.com": '.priceView-customer-price span, [data-testid="customer-price"], .priceView-hero-price span',
    "walmart.com": '[itemprop="price"], [data-testid="price-wrap"] span, span[data-automation-id="product-price"]',
    "newegg.com": "li.price-current, .price-current",
    "bhphotovideo.com": '[data-selenium="pricingPrice"], [data-selenium="uppedDecimalPriceFirst"]',
    "adorama.com": '[itemprop="price"], .price-final',
}


def get_price_selector(domain: str) -> str | None:
    """Return a CSS selector to wait for on this domain, or None if unknown."""
    return PRICE_WAIT_SELECTORS.get(domain)
