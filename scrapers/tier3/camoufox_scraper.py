"""Tier 3 Camoufox scraper — optional heavy dependency.

Fixes SCR-13/B9: captures real page.goto() response status instead of hardcoding 200.
Fixes SS-3a/SCR-3: uses structured ProxyConfig.playwright_dict for proxy auth.
Uses shared captcha signals (SCR-6).
"""

import logging
import random
import time

from api.config import settings
from proxy.credential_manager import KIND_RESIDENTIAL, resolve_proxy_credentials
from proxy.proxy_builder import build_sticky_proxy
from proxy.session_manager import SessionManager
from scrapers.base import ScrapeResult
from scrapers.captcha_signals import detect_captcha
from scrapers.navigation import navigate_and_capture

logger = logging.getLogger(__name__)


async def scrape(
    url: str,
    domain: str,
    geo: str | None = None,
    session_mgr: SessionManager | None = None,
    warm_up: bool = False,
) -> ScrapeResult:
    try:
        from camoufox.async_api import AsyncCamoufox
    except ImportError:
        return ScrapeResult(
            url=url,
            success=False,
            error="Camoufox not installed",
            tier_used=3,
        )

    username, password = resolve_proxy_credentials(KIND_RESIDENTIAL)
    session = (
        session_mgr.get_or_create(domain, geo or "US", username, password)
        if session_mgr
        else {"session_id": None}
    )

    proxy_config, sid = build_sticky_proxy(
        username,
        password,
        country=geo,
        session_id=session.get("session_id"),
    )

    launch_kwargs: dict = {"headless": True, "os": "windows", "humanize": True}
    # SS-3a fix: use structured proxy dict for Camoufox (same as Playwright format)
    if proxy_config and username:
        launch_kwargs["proxy"] = proxy_config.playwright_dict
        # geoip=True makes Camoufox align timezone/locale/coords with the proxy's
        # exit IP, which reduces fingerprint-based blocking (Camoufox warns when a
        # proxy is set without it). Requires the camoufox[geoip] extra (installed).
        launch_kwargs["geoip"] = True
        # Torch's ISP/residential proxies don't reliably relay HTTP/2 ALPN
        # negotiation over the CONNECT tunnel, which Firefox surfaces as a
        # protocol error (same root cause as the Chromium --disable-http2 fix
        # in tier2). Force HTTP/1.1 whenever we're going through a proxy.
        launch_kwargs["firefox_user_prefs"] = {
            "network.http.http2.enabled": False,
            "network.http.spdy.enabled": False,
            "network.http.spdy.enabled.http2": False,
        }

    start = time.time()
    try:
        async with AsyncCamoufox(**launch_kwargs) as browser:
            page = await browser.new_page()

            if warm_up:
                try:
                    await page.goto(
                        f"https://{domain}/", wait_until="domcontentloaded", timeout=20_000
                    )
                    await page.wait_for_timeout(800 + random.randint(0, 800))
                except Exception:
                    logger.debug("Warm-up navigation failed for %s — continuing", domain, exc_info=True)

            # Tolerate goto timeouts and wait for the price element to render
            # instead of a blanket networkidle wait. See scrapers/navigation.py.
            response, _timed_out = await navigate_and_capture(
                page, url, domain, goto_timeout=60_000, settle_ms=2000
            )

            load_ms = int((time.time() - start) * 1000)
            html = await page.content()

            # SCR-13 fix: capture real response status instead of hardcoding 200
            status = response.status if response else None
            captcha = detect_captcha(html, http_status=status)

            # Screenshot upload (reuse playwright's uploader, with SCR-14 safety)
            screenshot_bytes = await page.screenshot()
            from scrapers.tier2.playwright_scraper import _upload_screenshot
            s3_key = _upload_screenshot(url, screenshot_bytes)

        if session_mgr and sid:
            session_mgr.increment(domain, geo or "US")

        return ScrapeResult(
            url=url,
            success=status == 200 and not captcha,
            raw_html=html if (status == 200 and not captcha) else None,
            http_status=status,
            load_time_ms=load_ms,
            response_size_bytes=len(html.encode("utf-8")) if html else 0,
            captcha_detected=captcha,
            screenshot_path=s3_key,
            proxy_type="residential_sticky_camoufox",
            session_id=sid,
            proxy_url=proxy_config.url if proxy_config else None,
            tier_used=3,
        )
    except Exception as exc:
        return ScrapeResult(url=url, success=False, error=str(exc), tier_used=3)
