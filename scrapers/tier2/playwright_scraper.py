"""Tier 2 Playwright scraper — requires playwright browsers installed."""

import hashlib
import random
import time
from datetime import date

from api.config import settings
from proxy.proxy_builder import build_rotating_proxy, build_sticky_proxy
from proxy.session_manager import SessionManager
from scrapers.base import ScrapeResult

CAPTCHA_SIGNALS = [
    "cf-turnstile",
    "g-recaptcha",
    "i'm not a robot",
    "verification required",
    "access denied",
    "just a moment",
]


def _detect_captcha(html: str) -> bool:
    lower = html.lower()
    return any(signal in lower for signal in CAPTCHA_SIGNALS)


def _upload_screenshot(url: str, image_bytes: bytes) -> str:
    key = f"screenshots/{date.today()}/{hashlib.sha256(url.encode()).hexdigest()[:32]}.png"
    if not settings.s3_evidence_bucket:
        return key
    import boto3

    s3 = boto3.client(
        "s3",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
    )
    s3.put_object(
        Bucket=settings.s3_evidence_bucket,
        Key=key,
        Body=image_bytes,
        ContentType="image/png",
    )
    return key


async def scrape(
    url: str,
    domain: str,
    geo: str | None = None,
    use_sticky: bool = False,
    session_mgr: SessionManager | None = None,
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
        session = session_mgr.get_or_create(
            domain, geo or "US", settings.torch_username, settings.torch_password
        )
        proxy_url, sid = build_sticky_proxy(
            settings.torch_username,
            settings.torch_password,
            country=geo,
            session_id=session["session_id"],
        )
        proxy_type = "isp_sticky"
    else:
        proxy_url = build_rotating_proxy(
            settings.torch_username, settings.torch_password, country=geo
        )
        proxy_type = "residential_rotating"

    launch_kwargs: dict = {"headless": True}
    if proxy_url and settings.torch_username:
        launch_kwargs["proxy"] = {"server": proxy_url}

    start = time.time()
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(**launch_kwargs)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="en-US",
            )
            page = await context.new_page()
            response = await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            await page.wait_for_timeout(1500 + random.randint(0, 1000))

            load_ms = int((time.time() - start) * 1000)
            html = await page.content()
            captcha = _detect_captcha(html)
            screenshot_bytes = await page.screenshot(full_page=False)
            s3_key = _upload_screenshot(url, screenshot_bytes)
            status = response.status if response else None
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
            tier_used=2,
        )
    except Exception as exc:
        return ScrapeResult(url=url, success=False, error=str(exc), tier_used=2)
