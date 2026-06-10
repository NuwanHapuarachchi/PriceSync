"""Tier 3 Camoufox scraper — optional heavy dependency."""

import time

from api.config import settings
from proxy.proxy_builder import build_sticky_proxy
from proxy.session_manager import SessionManager
from scrapers.base import ScrapeResult

CAPTCHA_SIGNALS = [
    "cf-turnstile",
    "challenge-form",
    "checking if the site",
    "please enable js",
    "verification required",
]


def _detect_captcha(html: str) -> bool:
    lower = html.lower()
    return any(signal in lower for signal in CAPTCHA_SIGNALS)


async def scrape(
    url: str,
    domain: str,
    geo: str | None = None,
    session_mgr: SessionManager | None = None,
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

    session = (
        session_mgr.get_or_create(domain, geo or "US", settings.torch_username, settings.torch_password)
        if session_mgr
        else {"session_id": None}
    )

    proxy_url, sid = build_sticky_proxy(
        settings.torch_username,
        settings.torch_password,
        country=geo,
        session_id=session.get("session_id"),
    )

    launch_kwargs: dict = {"headless": True, "os": "windows", "humanize": True}
    if proxy_url and settings.torch_username:
        launch_kwargs["proxy"] = {"server": proxy_url}

    start = time.time()
    try:
        async with AsyncCamoufox(**launch_kwargs) as browser:
            page = await browser.new_page()
            await page.goto(url, wait_until="networkidle", timeout=60_000)
            await page.wait_for_timeout(2000)

            load_ms = int((time.time() - start) * 1000)
            html = await page.content()
            captcha = _detect_captcha(html)
            screenshot_bytes = await page.screenshot()
            from scrapers.tier2.playwright_scraper import _upload_screenshot

            s3_key = _upload_screenshot(url, screenshot_bytes)

        if session_mgr and sid:
            session_mgr.increment(domain, geo or "US")

        return ScrapeResult(
            url=url,
            success=not captcha,
            raw_html=html if not captcha else None,
            http_status=200,
            load_time_ms=load_ms,
            response_size_bytes=len(html.encode("utf-8")) if html else 0,
            captcha_detected=captcha,
            screenshot_path=s3_key,
            proxy_type="residential_sticky_camoufox",
            session_id=sid,
            tier_used=3,
        )
    except Exception as exc:
        return ScrapeResult(url=url, success=False, error=str(exc), tier_used=3)
