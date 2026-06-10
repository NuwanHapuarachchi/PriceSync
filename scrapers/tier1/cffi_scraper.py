import time

from curl_cffi.requests import AsyncSession

from api.config import settings
from proxy.proxy_builder import build_rotating_proxy
from scrapers.base import ScrapeResult

IMPERSONATE = "chrome124"

CAPTCHA_SIGNALS = [
    "cf-turnstile",
    "g-recaptcha",
    "i'm not a robot",
    "verification required",
    "access denied",
    "blocked",
]


def _detect_captcha(html: str) -> bool:
    lower = html.lower()
    return any(signal in lower for signal in CAPTCHA_SIGNALS)


async def scrape(url: str, geo: str | None = None, proxy_url: str | None = None) -> ScrapeResult:
    if not proxy_url and settings.torch_username and settings.torch_password:
        proxy_url = build_rotating_proxy(
            settings.torch_username, settings.torch_password, country=geo
        )

    start = time.time()
    try:
        async with AsyncSession(impersonate=IMPERSONATE) as session:
            kwargs: dict = {
                "timeout": 20,
                "headers": {
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                },
            }
            if proxy_url:
                kwargs["proxy"] = proxy_url
            response = await session.get(url, **kwargs)

        load_ms = int((time.time() - start) * 1000)
        text = response.text or ""
        captcha = _detect_captcha(text)
        return ScrapeResult(
            url=url,
            success=response.status_code == 200 and not captcha,
            raw_html=text if response.status_code == 200 else None,
            http_status=response.status_code,
            load_time_ms=load_ms,
            response_size_bytes=len(text.encode("utf-8")),
            captcha_detected=captcha,
            proxy_type="residential_rotating",
            tier_used=1,
        )
    except Exception as exc:
        return ScrapeResult(url=url, success=False, error=str(exc), tier_used=1)
