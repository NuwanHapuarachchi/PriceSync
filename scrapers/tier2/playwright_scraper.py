"""Tier 2 Playwright scraper — requires playwright browsers installed.

Fixes SS-3a/SCR-3: uses structured ProxyConfig.playwright_dict for proxy auth.
Fixes SCR-14: screenshot upload failure does not fail the scrape.
Uses shared captcha signals (SCR-6).
"""

import hashlib
import logging
import random
import time
from datetime import date

from api.config import settings
from proxy.credential_manager import (
    KIND_ISP,
    KIND_RESIDENTIAL,
    resolve_proxy_credentials,
)
from proxy.proxy_builder import (
    build_isp_proxy,
    build_rotating_proxy,
    build_sticky_proxy,
    isp_gateway_configured,
)
from proxy.proxy_lock import acquire_isp_lock, release_isp_lock
from proxy.session_manager import SessionManager
from scrapers.base import ScrapeResult
from scrapers.captcha_signals import detect_captcha
from scrapers.navigation import navigate_and_capture
from scrapers.stealth import STEALTH_INIT_SCRIPT, pick_fingerprint

logger = logging.getLogger(__name__)

# Module-level boto3 client to avoid per-request creation (S12 fix)
_s3_client = None


def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        import boto3
        _s3_client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        )
    return _s3_client


def _upload_screenshot(url: str, image_bytes: bytes) -> str | None:
    """Upload screenshot to S3. Returns the key on success, None on failure.

    SCR-14 fix: evidence failure ≠ scrape failure — errors are caught and logged.
    """
    key = f"screenshots/{date.today()}/{hashlib.sha256(url.encode()).hexdigest()[:32]}.png"
    if not settings.s3_evidence_bucket:
        try:
            import os
            os.makedirs(os.path.dirname(key), exist_ok=True)
            with open(key, "wb") as f:
                f.write(image_bytes)
            return key
        except Exception as local_exc:
            logger.warning("Failed to save screenshot locally: %s", local_exc)
            return None

    try:
        s3 = _get_s3_client()
        s3.put_object(
            Bucket=settings.s3_evidence_bucket,
            Key=key,
            Body=image_bytes,
            ContentType="image/png",
        )
        return key
    except Exception:
        logger.warning("Screenshot S3 upload failed for %s — writing locally", url)
        try:
            import os
            os.makedirs(os.path.dirname(key), exist_ok=True)
            with open(key, "wb") as f:
                f.write(image_bytes)
            return key
        except Exception as local_exc:
            logger.warning("Failed to save screenshot locally after S3 failure: %s", local_exc)
            return None


async def scrape(
    url: str,
    domain: str,
    geo: str | None = None,
    use_sticky: bool = False,
    session_mgr: SessionManager | None = None,
    warm_up: bool = False,
) -> ScrapeResult:
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return ScrapeResult(
            url=url,
            success=False,
            error="Playwright not installed",
            tier_used=2,
        )

    sid = None
    if use_sticky and session_mgr:
        username, password = resolve_proxy_credentials(KIND_ISP)
        session = session_mgr.get_or_create(domain, geo or "US", username, password)
        sid = session["session_id"]
        if isp_gateway_configured():
            # Real ISP gateway configured → use ISP creds directly (raw), exactly
            # like the working ISP path. ISP sub-users are geo-fixed, so no extra
            # password targeting is added.
            proxy_config = build_isp_proxy(username, password)
            proxy_type = "isp_sticky"
        else:
            # ISP gateway not configured yet → fall back to a residential sticky
            # session (instead of a broken ":0" host). Labelled honestly so logs/ML
            # reflect what was actually used.
            proxy_config, sid = build_sticky_proxy(
                username,
                password,
                country=geo,
                session_id=sid,
            )
            proxy_type = "residential_sticky"
    else:
        username, password = resolve_proxy_credentials(KIND_RESIDENTIAL)
        proxy_config = build_rotating_proxy(username, password, country=geo)
        proxy_type = "residential_rotating"

    launch_kwargs: dict = {"headless": True}
    # SS-3a fix: use structured proxy dict with separate server/username/password
    if proxy_config and username:
        launch_kwargs["proxy"] = proxy_config.playwright_dict
        # Torch's ISP/residential proxies don't reliably relay HTTP/2 ALPN
        # negotiation over the CONNECT tunnel, which Chromium surfaces as
        # net::ERR_HTTP2_PROTOCOL_ERROR instead of falling back on its own.
        # Force HTTP/1.1 whenever we're going through a proxy.
        launch_kwargs["args"] = ["--disable-http2"]

    user_agent, viewport = pick_fingerprint()
    start = time.time()

    # The ISP gateway is a single fixed IP with (typically) one concurrent
    # connection slot. Serialize isp_sticky requests across workers so we
    # don't collide with another worker's session and get a spurious auth
    # failure from Torch.
    isp_lock_token = None
    if proxy_type == "isp_sticky":
        isp_lock_token = await acquire_isp_lock()

    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(**launch_kwargs)
            context = await browser.new_context(
                viewport=viewport,
                user_agent=user_agent,
                locale="en-US",
            )
            # Patch the common headless-automation tells (navigator.webdriver,
            # plugins, window.chrome, ...) before any page script runs.
            await context.add_init_script(STEALTH_INIT_SCRIPT)
            page = await context.new_page()

            if warm_up:
                # High-risk domains: land on the homepage first so the session
                # has some navigation history before the product page, rather
                # than a single cold request straight to the target URL — bot
                # defenses that score navigation/session behavior (not just a
                # single request's fingerprint) are more likely to let this
                # through.
                try:
                    await page.goto(
                        f"https://{domain}/", wait_until="domcontentloaded", timeout=15_000
                    )
                    await page.wait_for_timeout(800 + random.randint(0, 800))
                except Exception:
                    logger.debug("Warm-up navigation failed for %s — continuing", domain, exc_info=True)

            # Tolerate goto timeouts and wait for the price element to render
            # (bestbuy stalls after the first response; Target/Amazon hydrate
            # the price after navigation). See scrapers/navigation.py.
            response, _timed_out = await navigate_and_capture(
                page, url, domain, goto_timeout=45_000
            )

            load_ms = int((time.time() - start) * 1000)
            html = await page.content()
            status = response.status if response else None
            captcha = detect_captcha(html, http_status=status)

            # SCR-14: screenshot upload is separate try/except
            screenshot_bytes = await page.screenshot(full_page=False)
            s3_key = _upload_screenshot(url, screenshot_bytes)

            await browser.close()

        if session_mgr and sid:
            session_mgr.increment(domain, geo or "US")

        return ScrapeResult(
            url=url,
            success=status == 200 and not captcha,
            raw_html=html,
            http_status=status,
            load_time_ms=load_ms,
            response_size_bytes=len(html.encode("utf-8")),
            captcha_detected=captcha,
            screenshot_path=s3_key,
            proxy_type=proxy_type,
            session_id=sid,
            proxy_url=proxy_config.url if proxy_config else None,
            tier_used=2,
        )
    except Exception as exc:
        return ScrapeResult(url=url, success=False, error=str(exc), tier_used=2)
    finally:
        if proxy_type == "isp_sticky":
            release_isp_lock(isp_lock_token)
