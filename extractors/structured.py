"""Structured-data price extractor (schema.org JSON-LD + Open Graph/meta tags).

Major retailers (Target, Walmart, B&H, Adorama, …) expose the canonical product
price and availability in schema.org JSON-LD and/or `<meta>` tags for SEO. Reading
those is far more reliable than brittle, frequently-changing CSS selectors.

Design choice — *correct price or no price*: the price is taken ONLY from
high-confidence structured data. If a page is blocked/partial and has no
structured price, this returns price=None rather than guessing the first dollar
amount on the page (which is how the generic extractor produced wrong prices).

Pure stdlib (json + re) — no third-party deps — so it is trivially unit-testable.
"""

import json
import re

_JSONLD_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)

_META_PRICE_RE = re.compile(
    r'<meta[^>]+(?:property=["\'](?:product:price:amount|og:price:amount)["\']'
    r'|itemprop=["\']price["\'])[^>]+content=["\']([0-9][0-9,]*\.?[0-9]*)["\']',
    re.IGNORECASE,
)
_META_PRICE_RE_REV = re.compile(
    r'<meta[^>]+content=["\']([0-9][0-9,]*\.?[0-9]*)["\'][^>]+'
    r'(?:property=["\'](?:product:price:amount|og:price:amount)["\']'
    r'|itemprop=["\']price["\'])',
    re.IGNORECASE,
)
_META_CURRENCY_RE = re.compile(
    r'<meta[^>]+(?:property=["\'](?:product:price:currency|og:price:currency)["\']'
    r'|itemprop=["\']priceCurrency["\'])[^>]+content=["\']([A-Za-z]{3})["\']',
    re.IGNORECASE,
)
_META_AVAIL_RE = re.compile(
    r'<meta[^>]+(?:property=["\']product:availability["\']'
    r'|itemprop=["\']availability["\'])[^>]+content=["\']([^"\']+)["\']',
    re.IGNORECASE,
)


def _to_price(val) -> float | None:
    """Coerce a JSON-LD/meta price value to a positive float, or None."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if val > 0 else None
    s = str(val).strip().replace(",", "")
    m = re.search(r"[0-9]+(?:\.[0-9]+)?", s)
    if not m:
        return None
    try:
        f = float(m.group(0))
    except ValueError:
        return None
    return f if f > 0 else None


def _availability_to_stock(val) -> str | None:
    """Map a schema.org availability / meta availability value to our convention."""
    if not val:
        return None
    v = str(val).lower()
    if any(k in v for k in ("outofstock", "out of stock", "soldout", "sold out", "discontinued")):
        return "out_of_stock"
    if any(k in v for k in ("limitedavailability", "backorder", "back order", "low stock")):
        return "low_stock"
    if any(k in v for k in ("instock", "in stock", "onlineonly", "online only", "preorder", "pre order")):
        return "in_stock"
    return None


def _iter_offers(node):
    """Yield offer-like dicts found anywhere in a parsed JSON-LD structure."""
    if isinstance(node, dict):
        offers = node.get("offers")
        if isinstance(offers, list):
            for o in offers:
                if isinstance(o, dict):
                    yield o
        elif isinstance(offers, dict):
            yield offers
        # Recurse into common container keys.
        for key in ("@graph", "mainEntity", "itemListElement", "hasVariant"):
            sub = node.get(key)
            if sub is not None:
                yield from _iter_offers(sub)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_offers(item)


def _price_from_offer(offer: dict):
    """Return (price, currency) from a schema.org Offer / AggregateOffer dict."""
    for key in ("price", "lowPrice", "highPrice"):
        p = _to_price(offer.get(key))
        if p is not None:
            return p, offer.get("priceCurrency")
    spec = offer.get("priceSpecification")
    specs = spec if isinstance(spec, list) else [spec] if isinstance(spec, dict) else []
    for s in specs:
        p = _to_price(s.get("price"))
        if p is not None:
            return p, s.get("priceCurrency") or offer.get("priceCurrency")
    return None, None


def _from_jsonld(html: str) -> dict | None:
    for raw in _JSONLD_RE.findall(html):
        raw = raw.strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (ValueError, TypeError):
            continue
        for offer in _iter_offers(payload):
            price, currency = _price_from_offer(offer)
            if price is not None:
                return {
                    "price": price,
                    "currency": (currency or "USD").upper(),
                    "stock_status": _availability_to_stock(offer.get("availability")),
                }
    return None


def _from_meta(html: str) -> dict | None:
    m = _META_PRICE_RE.search(html) or _META_PRICE_RE_REV.search(html)
    if not m:
        return None
    price = _to_price(m.group(1))
    if price is None:
        return None
    cur = _META_CURRENCY_RE.search(html)
    avail = _META_AVAIL_RE.search(html)
    return {
        "price": price,
        "currency": (cur.group(1).upper() if cur else "USD"),
        "stock_status": _availability_to_stock(avail.group(1) if avail else None),
    }


def extract(html: str) -> dict:
    """Extract {price, currency, stock_status, shipping_cost} from structured data.

    Tries JSON-LD first, then meta tags. shipping_cost is left None (structured
    data rarely carries a reliable per-item shipping figure).
    """
    result = {"price": None, "currency": None, "stock_status": None, "shipping_cost": None}
    if not html:
        return result
    found = _from_jsonld(html) or _from_meta(html)
    if found:
        result.update(found)
    return result
