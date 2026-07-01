"""Shared browser fingerprint-evasion helpers for the tier 2 (Playwright) scraper.

Playwright launched with defaults leaves behind automation tells that bot
defenses (Cloudflare, PerimeterX, Akamai, ...) fingerprint independently of
the proxy IP: a bare `navigator.webdriver` flag, an empty plugin list, and —
in this codebase specifically — one hardcoded UA/viewport reused for every
single request, which is itself a stable signature once correlated across the
rotating-IP pool. These helpers rotate the fingerprint per request and patch
the most common headless tells via an init script.
"""

import random

# Realistic desktop Chrome/Edge UA + matching viewport pairs.
FINGERPRINT_POOL: list[tuple[str, dict]] = [
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        {"width": 1280, "height": 800},
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        {"width": 1366, "height": 768},
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        {"width": 1536, "height": 864},
    ),
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36 Edg/123.0.0.0",
        {"width": 1440, "height": 900},
    ),
]


def pick_fingerprint() -> tuple[str, dict]:
    """Return a random (user_agent, viewport) pair for a new browser context."""
    return random.choice(FINGERPRINT_POOL)


# Patches the most common headless-automation tells left by a CDP-driven
# Chromium: navigator.webdriver, an empty plugins/mimeTypes list, a missing
# window.chrome object, and a permissions.query that never matches real
# browser behavior for the notifications permission.
STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
window.chrome = window.chrome || { runtime: {} };
const originalQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (parameters) => (
    parameters.name === 'notifications'
        ? Promise.resolve({ state: Notification.permission })
        : originalQuery(parameters)
);
"""
