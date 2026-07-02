"""Tests for normalizer.confidence_scorer — scrape result confidence scoring."""

from scrapers.base import ScrapeResult
from normalizer.confidence_scorer import compute_confidence, price_is_implausible


class TestPriceIsImplausible:
    def test_accessory_price_rejected_vs_our_price(self):
        # $3.98 scraped for a $150 product (the real Newegg accessory bug).
        assert price_is_implausible(3.98, anchor=150.0) is True

    def test_absurdly_high_price_rejected(self):
        assert price_is_implausible(9999.0, anchor=200.0) is True

    def test_genuine_competitive_difference_accepted(self):
        # Competitor half our price — legitimate undercut, must NOT be rejected.
        assert price_is_implausible(75.0, anchor=150.0) is False
        # Competitor double our price — also legitimate.
        assert price_is_implausible(300.0, anchor=150.0) is False

    def test_no_anchor_never_rejects(self):
        assert price_is_implausible(3.98, anchor=None) is False
        assert price_is_implausible(3.98, anchor=0) is False

    def test_none_price_never_rejects(self):
        assert price_is_implausible(None, anchor=150.0) is False


class TestHighConfidence:
    def test_perfect_tier1(self):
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

    def test_perfect_tier3(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=3,
            load_time_ms=3000,
            response_size_bytes=50000,
        )
        score = compute_confidence(result, price=99.99, stock="in_stock")
        assert score >= 0.9

    def test_tier1_with_price_gets_bonus(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=1,
            response_size_bytes=20000,
        )
        score = compute_confidence(result, price=99.99, stock="in_stock")
        assert score > 1.0 - 0.15  # base 1.0 + 0.05 bonus - no penalty


class TestLowConfidence:
    def test_captcha_detected(self):
        result = ScrapeResult(
            url="https://example.com",
            success=False,
            http_status=403,
            captcha_detected=True,
            tier_used=2,
        )
        score = compute_confidence(result, price=None, stock=None)
        assert score < 0.5

    def test_non_200_status(self):
        result = ScrapeResult(
            url="https://example.com",
            success=False,
            http_status=503,
            tier_used=1,
        )
        score = compute_confidence(result, price=None, stock=None)
        assert score <= 0.1


class TestBoundaryConditions:
    def test_never_below_zero(self):
        result = ScrapeResult(
            url="https://example.com",
            success=False,
            http_status=403,
            captcha_detected=True,
            tier_used=2,
            load_time_ms=15000,
            response_size_bytes=500,
        )
        score = compute_confidence(result, price=None, stock=None)
        assert score >= 0.0

    def test_never_above_one(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=1,
            load_time_ms=500,
            response_size_bytes=100000,
        )
        score = compute_confidence(result, price=99.99, stock="in_stock")
        assert score <= 1.0

    def test_missing_stock_small_penalty(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=2,
            response_size_bytes=20000,
        )
        with_stock = compute_confidence(result, price=99.99, stock="in_stock")
        without_stock = compute_confidence(result, price=99.99, stock=None)
        assert abs(with_stock - without_stock - 0.1) < 0.01

    def test_small_response_penalty(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=1,
            response_size_bytes=3000,  # < 5000 threshold
        )
        score = compute_confidence(result, price=99.99, stock="in_stock")
        result_large = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=1,
            response_size_bytes=20000,
        )
        score_large = compute_confidence(result_large, price=99.99, stock="in_stock")
        assert score < score_large

class TestHistoryDeviation:
    def test_bulk_price_far_below_history_penalized(self):
        # Extracted 0.01 but this SKU/domain has consistently priced ~1.00 —
        # likely a bulk-quantity price picked up instead of the unit price.
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=2,
            response_size_bytes=20000,
        )
        score = compute_confidence(result, price=0.01, stock="in_stock", history_median=1.00)
        baseline = compute_confidence(result, price=0.01, stock="in_stock", history_median=None)
        assert score < baseline

    def test_price_within_history_range_not_penalized(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=2,
            response_size_bytes=20000,
        )
        score = compute_confidence(result, price=1.05, stock="in_stock", history_median=1.00)
        baseline = compute_confidence(result, price=1.05, stock="in_stock", history_median=None)
        assert score == baseline

    def test_no_history_no_penalty(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=2,
            response_size_bytes=20000,
        )
        score = compute_confidence(result, price=99.99, stock="in_stock", history_median=None)
        assert score >= 0.9


    def test_slow_load_penalty(self):
        result = ScrapeResult(
            url="https://example.com",
            success=True,
            http_status=200,
            tier_used=1,
            load_time_ms=12000,  # > 10000 threshold
            response_size_bytes=20000,
        )
        score = compute_confidence(result, price=99.99, stock="in_stock")
        assert score < 1.0
