"""LLM-based price extractor — fallback for pages the deterministic chain can't parse.

This is the last resort in the extraction chain: bespoke selectors → structured
(JSON-LD/meta) → regex generic → **LLM**. It fires ONLY when everything cheaper
returns no price, and only when ``LLM_EXTRACTOR_ENABLED`` is on, so cost/latency
are bounded to the long tail of uncovered sites (see ``registry.build_extractor``).

Design guardrails (mirroring the deterministic extractors' "correct price or none"
principle):

* **Reasoning off, temperature 0** — the configured model (e.g. ``tencent/hy3:free``)
  is a reasoning model; left unchecked it burns the whole token budget "thinking"
  and returns empty content. ``reasoning.enabled=false`` makes it emit JSON directly.
* **Anti-hallucination** — the returned ``price`` MUST appear verbatim in the page's
  visible text, otherwise it is discarded (``price=None``). An LLM that invents a
  plausible number is exactly the failure mode the mandatory-currency regex was
  built to avoid, so we refuse to trust a price we can't see on the page.
* **Never raises** — any network/parse error returns the empty contract so the
  caller (dispatch validation + crawl extraction) degrades gracefully.

Uses OpenRouter's OpenAI-compatible chat-completions endpoint over httpx (already a
dependency). Results are memoised by page-content hash so the dispatch validation
call and the final crawl-extraction call for the same HTML cost only one request.
"""

import json
import logging
import re
from collections import OrderedDict

import httpx
from selectolax.parser import HTMLParser

from api.config import settings

logger = logging.getLogger(__name__)

_EMPTY: dict = {
    "price": None,
    "currency": None,
    "stock_status": None,
    "shipping_cost": None,
    "quantity": None,
    "price_breaks": None,
}

_VALID_STOCK = {"in_stock", "low_stock", "out_of_stock"}

_SYSTEM_PROMPT = (
    "You extract product pricing from the visible text of ONE e-commerce product "
    "page. Respond with ONLY a JSON object, no prose and no markdown fences. Keys: "
    "price (number or null), currency (ISO 4217 code such as USD/EUR/GBP or null), "
    "stock_status (exactly one of in_stock, low_stock, out_of_stock, or null), "
    "shipping_cost (number or null; use 0 when shipping is explicitly free). "
    "Return the MAIN product's current selling price — the price a buyer pays now "
    "for a single unit. Ignore list/was/RRP prices, per-item accessory or add-on "
    "prices, bundle totals, financing/monthly amounts, and 'customers also bought' "
    "items. Never guess: if a value is not clearly present, use null."
)

# Small LRU so the dispatch-validation call and the crawl-extraction call for the
# SAME html don't each hit the network. Keyed by a hash of the visible text.
_CACHE_MAX = 16
_cache: "OrderedDict[int, dict]" = OrderedDict()

_JSON_OBJ_RE = re.compile(r"\{.*\}", re.DOTALL)


def _visible_text(html: str) -> str:
    """Visible page text only — scripts/styles/head stripped (same basis the
    generic extractor uses), so the model isn't fed markup or metadata noise."""
    try:
        tree = HTMLParser(html)
        for tag in tree.css("script, style, noscript, head, meta, link, svg"):
            tag.decompose()
        return tree.text(separator=" ", strip=True)
    except Exception:
        return html


def _coerce_price(val) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if val > 0 else None
    s = str(val).strip()
    m = re.search(r"[0-9][0-9.,]*", s)
    if not m:
        return None
    raw = m.group(0)
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".") if raw.rfind(",") > raw.rfind(".") else raw.replace(",", "")
    elif "," in raw:
        # ambiguous: treat comma as thousands sep unless it's a 2-decimal tail
        raw = raw.replace(",", ".") if re.search(r",[0-9]{2}$", raw) else raw.replace(",", "")
    try:
        f = float(raw)
    except ValueError:
        return None
    return f if f > 0 else None


def _price_appears(price: float, text: str) -> bool:
    """True if the model's price is actually printed on the page (anti-hallucination).

    Generates the number in the common written forms — plain, US-grouped, and
    EU-grouped (thousands '.', decimal ',') — so both "1,299.99" and "1.299,99" on
    the page validate a model price of 1299.99, and an integer 1500 matches "1,500"
    or "1.500". Also checks a separator-stripped haystack as a catch-all.
    """
    ip = int(price)
    dec = f"{price:.2f}".split(".")[1]  # two-decimal fraction, e.g. "99"
    candidates = {
        f"{price:.2f}",                              # 1299.99
        f"{price:g}",                                # 1299.99 / 1500
        f"{price:.2f}".replace(".", ","),            # 1299,99  (EU decimal)
        f"{ip:,}.{dec}",                             # 1,299.99 (US grouped)
        f"{ip:,}".replace(",", ".") + f",{dec}",     # 1.299,99 (EU grouped)
    }
    if price == ip:
        candidates.update({str(ip), f"{ip:,}", f"{ip:,}".replace(",", ".")})
    stripped = text.replace("\xa0", "").replace(" ", "")
    return any(c in text or c in stripped for c in candidates)


def _parse_content(content: str | None) -> dict:
    if not content:
        return dict(_EMPTY)
    match = _JSON_OBJ_RE.search(content)
    if not match:
        return dict(_EMPTY)
    try:
        data = json.loads(match.group(0))
    except (ValueError, TypeError):
        return dict(_EMPTY)

    result = dict(_EMPTY)
    result["price"] = _coerce_price(data.get("price"))
    cur = data.get("currency")
    result["currency"] = str(cur).upper() if cur else None
    stock = data.get("stock_status")
    result["stock_status"] = stock if stock in _VALID_STOCK else None
    result["shipping_cost"] = _coerce_price(data.get("shipping_cost")) if data.get("shipping_cost") not in (None, 0) else (
        0.0 if data.get("shipping_cost") == 0 else None
    )
    if result["price"] is not None:
        result["quantity"] = 1.0
    return result


def _call_openrouter(text: str) -> str | None:
    """POST the page text to OpenRouter and return the assistant message content."""
    payload = {
        "model": settings.llm_extractor_model,
        "temperature": 0,
        "max_tokens": settings.llm_extractor_max_tokens,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"PAGE TEXT:\n{text}"},
        ],
    }
    if settings.llm_extractor_disable_reasoning:
        # OpenRouter reasoning models otherwise spend the whole token budget thinking
        # and return empty content. Disabling makes them emit JSON directly.
        payload["reasoning"] = {"enabled": False}
    if settings.llm_extractor_reasoning_effort:
        # Gemini 2.5/3.x Flash think by default (~90s); "none" cuts this to ~2s.
        payload["reasoning_effort"] = settings.llm_extractor_reasoning_effort
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        # Optional attribution headers OpenRouter recommends.
        "HTTP-Referer": "https://pricesync.local",
        "X-Title": "PriceSync LLM Extractor",
    }
    with httpx.Client(timeout=settings.llm_extractor_timeout) as client:
        resp = client.post(
            f"{settings.llm_extractor_base_url}/chat/completions",
            json=payload,
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"].get("content")


def extract(html: str) -> dict:
    """Extract {price, currency, stock_status, shipping_cost, quantity, price_breaks}
    via the LLM. Returns the empty contract (all None) when disabled, on any error,
    or when the model's price can't be verified against the page text."""
    if not html or not settings.llm_extractor_enabled or not settings.openrouter_api_key:
        return dict(_EMPTY)

    text = _visible_text(html)[: settings.llm_extractor_max_chars]
    if not text.strip():
        return dict(_EMPTY)

    key = hash(text)
    cached = _cache.get(key)
    if cached is not None:
        _cache.move_to_end(key)
        return dict(cached)

    result = dict(_EMPTY)
    try:
        content = _call_openrouter(text)
        parsed = _parse_content(content)
        if parsed["price"] is not None and not _price_appears(parsed["price"], text):
            logger.info(
                "LLM extractor discarding price %s — not found in page text (possible hallucination)",
                parsed["price"],
            )
            parsed["price"] = None
            parsed["quantity"] = None
        result = parsed
        logger.info("LLM extractor result: price=%s currency=%s stock=%s",
                    result["price"], result["currency"], result["stock_status"])
    except httpx.HTTPStatusError as exc:
        logger.warning("LLM extractor HTTP error %s: %s", exc.response.status_code, exc.response.text[:200])
    except Exception:
        logger.warning("LLM extractor call failed", exc_info=True)

    _cache[key] = dict(result)
    _cache.move_to_end(key)
    while len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)
    return result
