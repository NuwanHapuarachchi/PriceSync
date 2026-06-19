"""Tests for shared CAPTCHA detection used by all scraper tiers."""

from scrapers.captcha_signals import detect_captcha


class TestCaptchaDetection:
    def test_cloudflare_turnstile(self):
        assert detect_captcha('<div class="cf-turnstile"></div>') is True

    def test_recaptcha(self):
        assert detect_captcha('<div class="g-recaptcha"></div>') is True

    def test_not_a_robot(self):
        assert detect_captcha("<p>I'm not a robot</p>") is True

    def test_verification_required(self):
        assert detect_captcha("<h1>Verification Required</h1>") is True

    def test_access_denied_requires_block_status(self):
        assert detect_captcha("<h1>Access Denied</h1>") is False
        assert detect_captcha("<h1>Access Denied</h1>", http_status=403) is True

    def test_blocked_requires_block_status(self):
        assert detect_captcha("<p>Your request has been blocked</p>") is False
        assert detect_captcha("<p>Your request has been blocked</p>", http_status=429) is True

    def test_clean_page(self):
        assert detect_captcha("<html><body><p>$99.99</p></body></html>") is False

    def test_case_insensitive(self):
        assert detect_captcha("<p>ACCESS DENIED</p>", http_status=403) is True

    def test_just_a_moment(self):
        assert detect_captcha("<p>Just a moment...</p>") is True

    def test_challenge_form(self):
        assert detect_captcha('<form class="challenge-form"></form>') is True

    def test_checking_site(self):
        assert detect_captcha("<p>Checking if the site connection is secure</p>") is True

    def test_enable_js(self):
        assert detect_captcha("<noscript>Please enable JS and disable any ad blocker</noscript>") is True

    def test_amazon_captcha(self):
        assert detect_captcha("<p>Enter the characters you see below</p>") is True

    def test_cloudflare_security_verification(self):
        assert detect_captcha("<p>Performing security verification</p>") is True
        assert detect_captcha("<p>Performance & Security by Cloudflare</p>") is True

    def test_press_and_hold_challenges(self):
        assert detect_captcha("<h1>Robot or human?</h1><p>Activate and hold the button</p>") is True
        assert detect_captcha("<p>Press & Hold to confirm you are a human</p>") is True
