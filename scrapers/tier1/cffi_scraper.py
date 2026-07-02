"""Tier 1 curl_cffi scraper — lightweight HTTP client with browser impersonation.

Fixes SCR-12: warns/refuses when Torch creds are absent in production.
Fixes SCR-17: uses shared captcha_signals with status-code corroboration.
Fixes SCR-18: removes manual Accept-Encoding that perturbs fingerprint headers.
"""

import logging
import random
import time

from curl_cffi.requests import AsyncSession

from api.config import settings
from proxy.credential_manager import KIND_RESIDENTIAL, resolve_proxy_credentials
from proxy.proxy_builder import build_rotating_proxy
from scrapers.base import ScrapeResult
from scrapers.captcha_signals import detect_captcha

logger = logging.getLogger(__name__)

# Rotate the impersonated browser/TLS fingerprint instead of using one static
# profile for every request. A single fixed impersonate string is itself a
# recognizable signature once a site correlates it across many requests from
# the same rotating-IP pool.
IMPERSONATE_POOL = ("chrome120", "chrome123", "chrome124", "chrome131", "edge101")


async def scrape(url: str, geo: str | None = None, proxy_url: str | None = None) -> ScrapeResult:
    impersonate = random.choice(IMPERSONATE_POOL)
    username, password = resolve_proxy_credentials(KIND_RESIDENTIAL)
    if not proxy_url and username and password:
        proxy_config = build_rotating_proxy(username, password, country=geo)
        proxy_url = proxy_config.url
    elif not proxy_url:
        # SCR-12: warn when scraping without proxy
        if settings.environment.lower() == "production":
            logger.error(
                "Tier 1 scraping without proxy in production — Torch credentials missing! "
                "Set TORCH_USERNAME and TORCH_PASSWORD in environment."
            )
        else:
            logger.warning("Tier 1 scraping without proxy — Torch credentials not configured")

    start = time.time()
    try:
        async with AsyncSession(impersonate=impersonate) as session:
            kwargs: dict = {
                "timeout": 20,
                "headers": {
                    # SCR-18: only set Accept-Language, drop Accept-Encoding
                    # to avoid perturbing curl_cffi's carefully-ordered fingerprint
                    "Accept-Language": "en-US,en;q=0.9",
                },
            }
            if proxy_url:
                kwargs["proxy"] = proxy_url
            response = await session.get(url, **kwargs)

        load_ms = int((time.time() - start) * 1000)
        text = response.text or ""
        captcha = detect_captcha(text, http_status=response.status_code)
        return ScrapeResult(
            url=url,
            success=response.status_code == 200 and not captcha,
            raw_html=text if response.status_code == 200 else None,
            http_status=response.status_code,
            load_time_ms=load_ms,
            response_size_bytes=len(text.encode("utf-8")),
            captcha_detected=captcha,
            proxy_type="residential_rotating",
            proxy_url=proxy_url,
            tier_used=1,
        )
    except Exception as exc:
        return ScrapeResult(url=url, success=False, error=str(exc), tier_used=1)
