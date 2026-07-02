"""Shared navigation helper for the Playwright/Camoufox scrapers.

Two behaviours, both aimed at not throwing away an attempt that actually loaded:

* Tolerate goto timeouts. Heavy or anti-bot pages (e.g. bestbuy.com) frequently
  send the initial response and then stall on a hanging subresource, so a plain
  ``page.goto(..., wait_until="domcontentloaded")`` raises TimeoutError and the
  whole scrape is discarded even though the DOM — and often the price — is
  already present. We navigate with ``wait_until="commit"`` (resolves as soon as
  the response headers arrive, giving us the HTTP status) whenever we know a
  price selector to wait for, and treat a timeout as non-fatal.

* Wait for the price element to render. Client-rendered prices (Target, some
  Amazon layouts) appear after navigation completes; waiting for the selector
  lets the SPA hydrate before we snapshot. A missing selector is not an error —
  a challenge page simply never renders it, and we fall through and let the
  extractor return None (an honest failure, not a fabricated price).
"""

import logging
import random

from scrapers.price_selectors import get_price_selector

logger = logging.getLogger(__name__)


async def navigate_and_capture(
    page,
    url: str,
    domain: str,
    goto_timeout: int = 45_000,
    settle_ms: int = 1500,
):
    """Navigate to ``url`` and settle the page for extraction.

    Returns ``(response_or_None, timed_out)``. ``timed_out`` is True when the
    navigation did not complete cleanly; the caller can still read
    ``page.content()`` for whatever loaded.
    """
    selector = get_price_selector(domain)
    # "commit" gives us the HTTP status even when the page later stalls; without a
    # known price selector to gate on, fall back to domcontentloaded.
    wait_until = "commit" if selector else "domcontentloaded"

    response = None
    timed_out = False
    try:
        response = await page.goto(url, wait_until=wait_until, timeout=goto_timeout)
    except Exception as exc:  # TimeoutError or navigation error
        timed_out = True
        logger.info(
            "goto(%s) did not complete for %s (%s) — capturing partial page",
            wait_until,
            url,
            type(exc).__name__,
        )

    if selector:
        try:
            await page.wait_for_selector(
                selector, timeout=min(goto_timeout, 12_000), state="attached"
            )
        except Exception:
            logger.debug("Price selector absent for %s within wait window", domain)

    try:
        await page.wait_for_timeout(settle_ms + random.randint(0, 800))
    except Exception:
        pass

    return response, timed_out
