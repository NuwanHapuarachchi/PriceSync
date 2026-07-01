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

from normalizer.price_breaks import pick_unit_offer
from normalizer.stock_parser import parse_stock_status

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
_ITEMPROP_PRICE_TEXT_RE = re.compile(
    r'<[^>]+itemprop=["\']price["\'][^>]*>\s*(?:Now\s*)?([^<]+)</[^>]+>',
    re.IGNORECASE,
)
_PRICE_STRING_RE = re.compile(
    r'["\\](?:priceString|priceDisplay)["\\]\s*:\s*["\\]([^"\\]+)["\\]',
    re.IGNORECASE,
)
_NON_VISIBLE_RE = re.compile(
    r"<(script|style|noscript|head)\b[^>]*>.*?</\1>",
    re.DOTALL | re.IGNORECASE,
)
_TAG_RE = re.compile(r"<[^>]+>")


def _to_price(val) -> float | None:
    """Coerce a JSON-LD/meta price value to a positive float, or None."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if val > 0 else None
    s = str(val).strip().replace("\xa0", " ").replace("&nbsp;", " ")
    m = re.search(r"[0-9][0-9\s.,]*", s)
    if not m:
        return None
    raw = re.sub(r"\s+", "", m.group(0))
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    else:
        raw = raw.replace(",", "")
    try:
        f = float(raw)
    except ValueError:
        return None
    return f if f > 0 else None


def _get_ci(node: dict, *keys):
    wanted = {key.lower() for key in keys}
    for key, value in node.items():
        if str(key).lower() in wanted:
            return value
    return None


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
        offers = _get_ci(node, "offers")
        if isinstance(offers, list):
            for o in offers:
                if isinstance(o, dict):
                    yield o
        elif isinstance(offers, dict):
            yield offers
        # Recurse into common container keys.
        for key in ("@graph", "mainEntity", "itemListElement", "hasVariant", "conditionOffers"):
            sub = _get_ci(node, key)
            if sub is not None:
                yield from _iter_offers(sub)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_offers(item)


def _price_from_offer(offer: dict):
    """Return (price, currency) from a schema.org Offer / AggregateOffer dict."""
    for key in ("price", "currentPrice", "salePrice", "finalPrice", "lowPrice", "highPrice"):
        p = _to_price(_get_ci(offer, key))
        if p is not None:
            return p, _get_ci(offer, "priceCurrency", "currency")
    spec = _get_ci(offer, "priceSpecification")
    specs = spec if isinstance(spec, list) else [spec] if isinstance(spec, dict) else []
    for s in specs:
        p = _to_price(_get_ci(s, "price"))
        if p is not None:
            return p, _get_ci(s, "priceCurrency", "currency") or _get_ci(offer, "priceCurrency", "currency")
    nested = _get_ci(offer, "price")
    if isinstance(nested, dict):
        p = _to_price(_get_ci(nested, "price", "value"))
        if p is not None:
            return p, _get_ci(nested, "priceCurrency", "currency") or _get_ci(offer, "priceCurrency", "currency")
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

        offers_with_price = []
        for offer in _iter_offers(payload):
            price, currency = _price_from_offer(offer)
            if price is not None:
                offers_with_price.append((offer, price, currency))

        if not offers_with_price:
            continue

        # Multiple offers with per-offer eligibleQuantity are price breaks
        # (e.g. 1 -> $0.10, 100 -> $0.05) — pick the qty=1/lowest-quantity
        # offer as the canonical, comparable price rather than the cheapest
        # bulk-quantity offer. Falls back to the first valid offer (existing
        # behavior) when no quantity info is present at all.
        picked = pick_unit_offer(offers_with_price, _get_ci)
        if picked is not None:
            canonical_idx, breaks = picked
            offer, price, currency = offers_with_price[canonical_idx]
        else:
            offer, price, currency = offers_with_price[0]
            breaks = None

        result = {
            "price": price,
            "currency": (currency or "USD").upper(),
            "stock_status": _availability_to_stock(
                _get_ci(offer, "availability", "availabilityStatus")
            ),
        }
        if breaks:
            result["quantity"] = breaks[0]["quantity"]
            result["price_breaks"] = breaks
        return result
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


def _from_itemprop_text(html: str) -> dict | None:
    match = _ITEMPROP_PRICE_TEXT_RE.search(html)
    if not match:
        return None
    price = _to_price(match.group(1))
    if price is None:
        return None
    cur = _META_CURRENCY_RE.search(html)
    return {
        "price": price,
        "currency": (cur.group(1).upper() if cur else "USD"),
        "stock_status": None,
    }


def _from_embedded_price_string(html: str) -> dict | None:
    # Last-resort app-state fallback for sites that serialize offer values as
    # escaped JSON strings. Still requires an explicit priceString/priceDisplay key.
    for match in _PRICE_STRING_RE.finditer(html):
        price = _to_price(match.group(1))
        if price is not None:
            currency = "USD"
            value = match.group(1)
            if "€" in value:
                currency = "EUR"
            elif "£" in value:
                currency = "GBP"
            elif "A$" in value or "AUD" in value.upper():
                currency = "AUD"
            return {"price": price, "currency": currency, "stock_status": None}
    return None


def _visible_stock_status(html: str) -> str | None:
    visible = _NON_VISIBLE_RE.sub(" ", html)
    visible = _TAG_RE.sub(" ", visible)
    visible = re.sub(r"\s+", " ", visible)
    return parse_stock_status(visible)


def extract(html: str) -> dict:
    """Extract {price, currency, stock_status, shipping_cost, quantity, price_breaks}
    from structured data.

    Tries JSON-LD first, then meta tags. shipping_cost is left None (structured
    data rarely carries a reliable per-item shipping figure). `quantity` is the
    quantity the returned `price` corresponds to (defaults to 1 when no explicit
    price-break data is found); `price_breaks` holds the full quantity/price
    table when the source page publishes one (e.g. distributor pricing).
    """
    result = {
        "price": None,
        "currency": None,
        "stock_status": None,
        "shipping_cost": None,
        "quantity": None,
        "price_breaks": None,
    }
    if not html:
        return result
    found = _from_jsonld(html) or _from_meta(html) or _from_itemprop_text(html) or _from_embedded_price_string(html)
    if found:
        result.update(found)
        if result["price"] is not None and result["quantity"] is None:
            result["quantity"] = 1.0
    if result["stock_status"] is None:
        result["stock_status"] = _visible_stock_status(html)
    return result
