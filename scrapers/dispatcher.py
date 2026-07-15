"""Tier dispatcher — routes scraping requests through the 3-tier fallback chain.

Fixes SS-2/SCR-2: escalates on ANY failure (not just captcha_detected).
Fixes SCR-8: records actual proxy type used (not overwriting with router decision).
Fixes SCR-9: retires sticky sessions on block.
"""

import logging
from collections.abc import Callable

import tldextract

from api.config import settings
from proxy.router import get_routing_decision
from proxy.session_manager import SessionManager
from scrapers.base import ScrapeResult
from scrapers.tier1 import cffi_scraper as t1  # kept; only used when scraper_min_tier == 1
from scrapers.tier2 import playwright_scraper as t2
from scrapers.tier3 import camoufox_scraper as t3

logger = logging.getLogger(__name__)

MAX_TIER_FALLBACKS = 3

DOMAIN_TIER_HINTS = {
    "mouser.com": 2,
    "amazon.com": 2,
    "bestbuy.com": 1,
    "newegg.com": 1,
}

# Errors that are permanent and should not trigger tier escalation
PERMANENT_ERRORS = frozenset({
    "competitor_url not found",
})


def _missing_required_price(result: ScrapeResult, extractor: Callable[[str], dict] | None) -> bool:
    if not extractor or not result.success or not result.raw_html:
        return False
    try:
        extracted = extractor(result.raw_html)
    except Exception:
        logger.warning("Extractor failed during dispatch validation", exc_info=True)
        return True
    return extracted.get("price") is None


def _should_escalate(result: ScrapeResult) -> bool:
    """Determine if a failed result should escalate to the next tier.

    Returns True for:
    - CAPTCHA detected
    - HTTP 403/429/503
    - Timeouts, connection errors
    - Import errors (tier not installed)
    - Any non-success result except permanent errors
    """
    if result.success:
        return False

    # Don't escalate permanent errors
    if result.error and any(pe in result.error for pe in PERMANENT_ERRORS):
        return False

    return True


async def dispatch(
    url: str,
    geo: str | None,
    session_mgr: SessionManager,
    features: dict,
    extractor: Callable[[str], dict] | None = None,
) -> tuple[ScrapeResult, dict]:
    domain = tldextract.extract(url).top_domain_under_public_suffix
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
    # Domains the router has flagged as elevated risk get a homepage warm-up
    # before the product page (session/navigation history), instead of only
    # relying on IP/fingerprint rotation to dodge blocks.
    warm_up = decision["action"] in ("switch_isp", "slow_down")

    # Tier 1 (curl) is disabled by default (scraper_min_tier=2) because its
    # partial/blocked HTML produced inaccurate prices. The tier-1 branch below is
    # kept intact; set SCRAPER_MIN_TIER=1 to wire it back in.
    base_tier = max(DOMAIN_TIER_HINTS.get(domain, 1), settings.scraper_min_tier)
    if decision["action"] == "switch_isp":
        base_tier = max(base_tier, 2)

    result: ScrapeResult | None = None
    for tier in range(base_tier, MAX_TIER_FALLBACKS + 1):
        if tier == 1:
            result = await t1.scrape(url, geo=geo)
        elif tier == 2:
            result = await t2.scrape(
                url, domain, geo=geo, use_sticky=use_sticky, session_mgr=session_mgr, warm_up=warm_up
            )
        else:
            result = await t3.scrape(
                url, domain, geo=geo, session_mgr=session_mgr, warm_up=warm_up
            )

        if result.success and _missing_required_price(result, extractor):
            result.success = False
            result.error = "price extraction missing"
            logger.info(
                "Tier %d returned a page for %s but no price was extracted — escalating",
                tier,
                domain,
            )

        if result.success:
            # Preserve the actual proxy_type from the scraper, don't overwrite
            # with the router's decision label (SCR-8 fix)
            return result, decision

        # SCR-9: Retire sticky session on block
        if use_sticky and session_mgr and (result.captcha_detected or result.http_status in (403, 429, 503)):
            session_mgr.retire(domain, geo or "US")
            logger.info("Retired sticky session for %s/%s after block", domain, geo or "US")

        # SS-2 fix: Escalate on ANY failure, not just captcha
        if _should_escalate(result) and tier < MAX_TIER_FALLBACKS:
            logger.info(
                "Tier %d failed for %s (captcha=%s, status=%s, error=%s) — escalating to tier %d",
                tier, domain, result.captcha_detected, result.http_status, result.error, tier + 1,
            )
            continue
        break

    return (
        result
        or ScrapeResult(url=url, success=False, error="All tiers exhausted"),
        decision,
    )
