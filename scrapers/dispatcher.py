import tldextract

from proxy.router import get_routing_decision
from proxy.session_manager import SessionManager
from scrapers.base import ScrapeResult
from scrapers.tier1 import cffi_scraper as t1
from scrapers.tier2 import playwright_scraper as t2
from scrapers.tier3 import camoufox_scraper as t3

MAX_TIER_FALLBACKS = 3

DOMAIN_TIER_HINTS = {
    "mouser.com": 2,
    "amazon.com": 2,
    "bestbuy.com": 1,
    "newegg.com": 1,
}


async def dispatch(
    url: str,
    geo: str | None,
    session_mgr: SessionManager,
    features: dict,
) -> tuple[ScrapeResult, dict]:
    domain = tldextract.extract(url).registered_domain
    decision = get_routing_decision(features)

    if decision["action"] == "abort":
        return (
            ScrapeResult(
                url=url,
                success=False,
                error="ML optimizer aborted — risk too high",
                tier_used=0,
            ),
            decision,
        )

    proxy_type = decision["proxy_type"]
    use_sticky = proxy_type in ("isp_sticky", "residential_sticky_camoufox")

    base_tier = DOMAIN_TIER_HINTS.get(domain, 1)
    if decision["action"] == "switch_isp":
        base_tier = max(base_tier, 2)

    result: ScrapeResult | None = None
    for tier in range(base_tier, MAX_TIER_FALLBACKS + 1):
        if tier == 1:
            result = await t1.scrape(url, geo=geo)
        elif tier == 2:
            result = await t2.scrape(
                url, domain, geo=geo, use_sticky=use_sticky, session_mgr=session_mgr
            )
        else:
            result = await t3.scrape(url, domain, geo=geo, session_mgr=session_mgr)

        if result.success:
            result.proxy_type = proxy_type or result.proxy_type
            return result, decision

        if result.captcha_detected and tier < MAX_TIER_FALLBACKS:
            continue
        break

    return (
        result
        or ScrapeResult(url=url, success=False, error="All tiers exhausted"),
        decision,
    )
