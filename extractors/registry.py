from collections.abc import Callable

from api.config import settings
from extractors import amazon, bestbuy, generic, llm, mouser, newegg, structured

EXTRACTORS = {
    "newegg.com": newegg.extract,
    "amazon.com": amazon.extract,
    "bestbuy.com": bestbuy.extract,
    "mouser.com": mouser.extract,
    # Sites without bespoke selectors use the shared schema.org JSON-LD / meta-tag
    # extractor. It returns a correct price or None (never a bare-number guess),
    # which is why these were previously showing wrong prices via generic.extract.
    "target.com": structured.extract,
    "walmart.com": structured.extract,
    "bhphotovideo.com": structured.extract,
    "adorama.com": structured.extract,
    "antonline.com": structured.extract,
    "mwave.com.au": structured.extract,
    "pccomponentes.com": structured.extract,
    "caseking.de": structured.extract,
}


def get_extractor(domain: str) -> Callable[[str], dict]:
    """The deterministic extractor for a domain (bespoke selector, structured, or
    generic regex). Identity-stable — used directly by tests and as the base of the
    LLM-fallback composite below."""
    return EXTRACTORS.get(domain, generic.extract)


def _backfill(primary: dict, secondary: dict | None) -> dict:
    """Fill None stock/shipping fields on `primary` from `secondary`."""
    merged = dict(primary)
    if secondary:
        for key in ("stock_status", "shipping_cost"):
            if merged.get(key) is None and secondary.get(key) is not None:
                merged[key] = secondary[key]
    return merged


def build_extractor(domain: str) -> Callable[[str], dict]:
    """Extractor used by the crawl pipeline: the deterministic extractor, combined
    with the LLM extractor when ``LLM_EXTRACTOR_ENABLED`` is on.

    Two modes, because the deterministic extractors differ in trustworthiness:

    * **Known domain** (bespoke selectors or structured JSON-LD/meta): trusted, so
      it runs first and the LLM only backstops a null result.
    * **Unknown domain** (would fall to ``generic``): ``generic`` grabs the first
      ``$N`` on the page — a bare-number guess that's frequently wrong (e.g. it
      scraped a $1.99 add-on off an Apple product page). Here the LLM runs FIRST and
      ``generic`` is only the last resort if the LLM yields nothing. This is the
      whole reason the LLM fallback exists, so we don't ship generic's wrong price.

    Either way stock/shipping found by the deterministic pass are backfilled onto the
    LLM result. ``get_extractor`` stays identity-stable for existing callers/tests.
    """
    base = get_extractor(domain)
    if not settings.llm_extractor_enabled:
        return base

    base_is_generic = base is generic.extract

    def composite(html: str) -> dict:
        if base_is_generic:
            # Unknown domain: prefer the LLM over generic's unreliable bare-number grab.
            llm_result = llm.extract(html)
            if llm_result.get("price") is not None:
                return _backfill(llm_result, base(html))
            return base(html)

        # Known domain with a trusted extractor: LLM only backstops a miss.
        result = base(html)
        if result and result.get("price") is not None:
            return result
        llm_result = llm.extract(html)
        if llm_result.get("price") is None:
            return result if result else llm_result
        return _backfill(llm_result, result)

    return composite
