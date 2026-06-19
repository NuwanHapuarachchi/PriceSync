"""Shared CAPTCHA/block detection signals — used by all scraper tiers.

Fixes SCR-6: centralizes divergent signal lists and adds Amazon-specific signals.
"""

# Universal signals (all tiers)
COMMON_SIGNALS = [
    "cf-turnstile",
    "g-recaptcha",
    "i'm not a robot",
    "verification required",
    "performing security verification",
    "security service to protect against malicious bots",
    "performance & security by cloudflare",
    "robot or human",
    "activate and hold",
    "press & hold",
    "press and hold",
    "confirm you are a human",
    "confirm that you're human",
    "challenge-form",
    "checking if the site",
    "please enable js",
    "just a moment",
]

# Amazon-specific CAPTCHA / interstitial
AMAZON_SIGNALS = [
    "enter the characters you see below",
    "api-services-support@amazon.com",
    "opfcaptcha",
    "type the characters you see in this image",
]

# Generic block signals — these require status-code corroboration (403/429/503)
# to avoid false-positives from ad-block scripts and product descriptions.
SOFT_BLOCK_SIGNALS = [
    "access denied",
    "blocked",
]

# Combined set for quick matching
ALL_SIGNALS = COMMON_SIGNALS + AMAZON_SIGNALS


def detect_captcha(html: str, http_status: int | None = None) -> bool:
    """Detect CAPTCHA or block page in HTML content.

    Soft-block keywords ('access denied', 'blocked') only trigger if the
    HTTP status code confirms a block (403, 429, 503) to reduce false positives
    on normal pages that contain ad-block detection JS or product text.
    """
    lower = html.lower()

    # Hard signals — always indicate a CAPTCHA/challenge
    if any(signal in lower for signal in ALL_SIGNALS):
        return True

    # Soft signals — only if corroborated by a block status code
    if http_status in (403, 429, 503):
        if any(signal in lower for signal in SOFT_BLOCK_SIGNALS):
            return True

    return False
