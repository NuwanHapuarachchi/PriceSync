from scrapers.base import ScrapeResult
from normalizer.confidence_scorer import compute_confidence


def test_high_confidence_tier1():
    result = ScrapeResult(
        url="https://example.com",
        success=True,
        http_status=200,
        tier_used=1,
        load_time_ms=1200,
        response_size_bytes=12000,
    )
    score = compute_confidence(result, price=99.99, stock="in_stock")
    assert score >= 0.9


def test_low_confidence_captcha():
    result = ScrapeResult(
        url="https://example.com",
        success=False,
        http_status=403,
        captcha_detected=True,
        tier_used=2,
    )
    score = compute_confidence(result, price=None, stock=None)
    assert score < 0.5
