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


def build_extractor(domain: str) -> Callable[[str], dict]:
    """Extractor used by the crawl pipeline: the deterministic extractor, wrapped
    with the LLM fallback when ``LLM_EXTRACTOR_ENABLED`` is on.

    The LLM only runs when the deterministic extractor returns no price, so bespoke/
    structured/regex handle the covered sites for free and the model is reserved for
    the long tail (uncovered domains, redesigned markup). When the LLM finds a price
    but the deterministic pass found other fields (stock/shipping), we keep those.
    """
    base = get_extractor(domain)
    if not settings.llm_extractor_enabled:
        return base

    def composite(html: str) -> dict:
        result = base(html)
        if result and result.get("price") is not None:
            return result
        llm_result = llm.extract(html)
        if llm_result.get("price") is None:
            return result if result else llm_result
        # LLM recovered the price; backfill any fields the deterministic pass found.
        merged = dict(llm_result)
        if result:
            for key in ("stock_status", "shipping_cost"):
                if merged.get(key) is None and result.get(key) is not None:
                    merged[key] = result[key]
        return merged

    return composite
