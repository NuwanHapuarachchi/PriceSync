"""Tests for CAPTCHA detection across all three scraper tiers."""

from scrapers.tier1.cffi_scraper import _detect_captcha as detect_t1
from scrapers.tier2.playwright_scraper import _detect_captcha as detect_t2
from scrapers.tier3.camoufox_scraper import _detect_captcha as detect_t3


class TestTier1CaptchaDetection:
    def test_cloudflare_turnstile(self):
        assert detect_t1('<div class="cf-turnstile"></div>') is True

    def test_recaptcha(self):
        assert detect_t1('<div class="g-recaptcha"></div>') is True

    def test_not_a_robot(self):
        assert detect_t1("<p>I'm not a robot</p>") is True

    def test_verification_required(self):
        assert detect_t1("<h1>Verification Required</h1>") is True

    def test_access_denied(self):
        assert detect_t1("<h1>Access Denied</h1>") is True

    def test_blocked(self):
        assert detect_t1("<p>Your request has been blocked</p>") is True

    def test_clean_page(self):
        assert detect_t1("<html><body><p>$99.99</p></body></html>") is False

    def test_case_insensitive(self):
        assert detect_t1("<p>ACCESS DENIED</p>") is True


class TestTier2CaptchaDetection:
    def test_cloudflare_turnstile(self):
        assert detect_t2('<div class="cf-turnstile"></div>') is True

    def test_just_a_moment(self):
        assert detect_t2("<p>Just a moment...</p>") is True

    def test_clean_page(self):
        assert detect_t2("<html><body><p>Product info</p></body></html>") is False


class TestTier3CaptchaDetection:
    def test_cloudflare_turnstile(self):
        assert detect_t3('<div class="cf-turnstile"></div>') is True

    def test_challenge_form(self):
        assert detect_t3('<form class="challenge-form"></form>') is True

    def test_checking_site(self):
        assert detect_t3("<p>Checking if the site connection is secure</p>") is True

    def test_enable_js(self):
        assert detect_t3("<noscript>Please enable JS and disable any ad blocker</noscript>") is True

    def test_clean_page(self):
        assert detect_t3("<html><body><p>Product info</p></body></html>") is False
