"""Tests for scrapers.dispatcher — tier selection and fallback logic."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from scrapers.base import ScrapeResult
from scrapers.dispatcher import DOMAIN_TIER_HINTS, dispatch


@pytest.fixture
def mock_session_mgr():
    return MagicMock()


@pytest.fixture
def low_risk_features():
    return {
        "prior_block_rate_7d": 0.1,
        "proxy_type_label": "residential_rotating",
        "proxy_type": 0,
        "domain_hash": 12345,
    }


@pytest.fixture
def high_risk_features():
    return {
        "prior_block_rate_7d": 0.95,
        "captcha_signal": 1,
        "http_status": 403,
    }


class TestDomainTierHints:
    def test_mouser_starts_at_tier2(self):
        assert DOMAIN_TIER_HINTS.get("mouser.com") == 2

    def test_amazon_starts_at_tier2(self):
        assert DOMAIN_TIER_HINTS.get("amazon.com") == 2

    def test_newegg_starts_at_tier1(self):
        assert DOMAIN_TIER_HINTS.get("newegg.com") == 1

    def test_bestbuy_starts_at_tier1(self):
        assert DOMAIN_TIER_HINTS.get("bestbuy.com") == 1

    def test_unknown_defaults_to_1(self):
        assert DOMAIN_TIER_HINTS.get("unknown.com", 1) == 1


@pytest.mark.asyncio
class TestDispatchAbort:
    async def test_ml_abort_returns_failure(self, mock_session_mgr, high_risk_features):
        abort_decision = {"action": "abort", "proxy_type": None, "block_risk": 0.95}
        with patch("scrapers.dispatcher.get_routing_decision", return_value=abort_decision):
            result, decision = await dispatch(
                "https://www.example.com/product",
                "US",
                mock_session_mgr,
                high_risk_features,
            )
        assert decision == abort_decision
        assert result.success is False
        assert "abort" in (result.error or "").lower()
        assert result.tier_used == 0


@pytest.mark.asyncio
class TestDispatchTierFallback:
    @pytest.fixture(autouse=True)
    def enable_tier1_for_tier1_tests(self, monkeypatch):
        """Keep tier-selection tests independent from the production default.

        Production starts at Tier 2. These tests explicitly exercise the retained
        Tier 1 path, so pin the setting locally instead of reaching a live Tier 2
        browser when the environment default changes.
        """
        monkeypatch.setattr("scrapers.dispatcher.settings.scraper_min_tier", 1)

    async def test_tier1_success_returns_immediately(self, mock_session_mgr, low_risk_features):
        success_result = ScrapeResult(
            url="https://www.newegg.com/product", success=True, tier_used=1
        )
        with patch("scrapers.dispatcher.t1") as mock_t1:
            mock_t1.scrape = AsyncMock(return_value=success_result)
            result, decision = await dispatch(
                "https://www.newegg.com/product",
                "US",
                mock_session_mgr,
                low_risk_features,
            )
            assert result.success is True
            assert result.tier_used == 1
            mock_t1.scrape.assert_called_once()

    async def test_tier1_without_price_escalates_to_tier2(self, mock_session_mgr, low_risk_features):
        t1_result = ScrapeResult(
            url="https://www.newegg.com/product",
            success=True,
            raw_html="<html>No price here</html>",
            tier_used=1,
        )
        t2_result = ScrapeResult(
            url="https://www.newegg.com/product",
            success=True,
            raw_html="<html>$1,999.99</html>",
            tier_used=2,
        )
        extractor = lambda html: {"price": 1999.99 if "$" in html else None}
        with (
            patch("scrapers.dispatcher.t1") as mock_t1,
            patch("scrapers.dispatcher.t2") as mock_t2,
        ):
            mock_t1.scrape = AsyncMock(return_value=t1_result)
            mock_t2.scrape = AsyncMock(return_value=t2_result)
            result, _ = await dispatch(
                "https://www.newegg.com/product",
                "US",
                mock_session_mgr,
                low_risk_features,
                extractor=extractor,
            )
            assert result.success is True
            assert result.tier_used == 2

    async def test_tier1_captcha_escalates_to_tier2(self, mock_session_mgr, low_risk_features):
        t1_fail = ScrapeResult(
            url="https://www.newegg.com/product",
            success=False,
            captcha_detected=True,
            tier_used=1,
        )
        t2_success = ScrapeResult(
            url="https://www.newegg.com/product", success=True, tier_used=2
        )
        with (
            patch("scrapers.dispatcher.t1") as mock_t1,
            patch("scrapers.dispatcher.t2") as mock_t2,
        ):
            mock_t1.scrape = AsyncMock(return_value=t1_fail)
            mock_t2.scrape = AsyncMock(return_value=t2_success)
            result, decision = await dispatch(
                "https://www.newegg.com/product",
                "US",
                mock_session_mgr,
                low_risk_features,
            )
            assert result.success is True
            assert result.tier_used == 2

    async def test_all_tiers_fail_returns_last(self, mock_session_mgr, low_risk_features):
        t1_fail = ScrapeResult(
            url="https://www.newegg.com/product",
            success=False,
            captcha_detected=True,
            tier_used=1,
        )
        t2_fail = ScrapeResult(
            url="https://www.newegg.com/product",
            success=False,
            captcha_detected=True,
            tier_used=2,
        )
        t3_fail = ScrapeResult(
            url="https://www.newegg.com/product",
            success=False,
            captcha_detected=True,
            tier_used=3,
        )
        with (
            patch("scrapers.dispatcher.t1") as mock_t1,
            patch("scrapers.dispatcher.t2") as mock_t2,
            patch("scrapers.dispatcher.t3") as mock_t3,
        ):
            mock_t1.scrape = AsyncMock(return_value=t1_fail)
            mock_t2.scrape = AsyncMock(return_value=t2_fail)
            mock_t3.scrape = AsyncMock(return_value=t3_fail)
            result, decision = await dispatch(
                "https://www.newegg.com/product",
                "US",
                mock_session_mgr,
                low_risk_features,
            )
            assert result.success is False

    async def test_amazon_starts_at_tier2(self, mock_session_mgr, low_risk_features):
        t2_success = ScrapeResult(
            url="https://www.amazon.com/dp/B123", success=True, tier_used=2
        )
        with (
            patch("scrapers.dispatcher.t1") as mock_t1,
            patch("scrapers.dispatcher.t2") as mock_t2,
        ):
            mock_t2.scrape = AsyncMock(return_value=t2_success)
            result, _ = await dispatch(
                "https://www.amazon.com/dp/B123",
                "US",
                mock_session_mgr,
                low_risk_features,
            )
            # Tier 1 should not be called for amazon.com
            mock_t1.scrape.assert_not_called()
            assert result.tier_used == 2
