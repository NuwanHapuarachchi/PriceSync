from unittest.mock import MagicMock, patch

from scrapers.base import ScrapeResult
from workers.tasks.crawl import (
    _capture_evidence_screenshot,
    _mark_blocked_html,
    crawl_sku_competitor,
)


def test_blocked_html_is_marked_before_extraction():
    result = ScrapeResult(
        url="https://www.walmart.com/ip/example",
        success=True,
        raw_html="<h1>Robot or human?</h1><p>Activate and hold the button to confirm that you're human.</p>",
        http_status=200,
        tier_used=2,
    )

    _mark_blocked_html(result)

    assert result.success is False
    assert result.captcha_detected is True
    assert result.error == "captcha detected in response body"


def test_clean_html_remains_extractable():
    result = ScrapeResult(
        url="https://www.walmart.com/ip/example",
        success=True,
        raw_html='<script type="application/ld+json">{"offers":{"price":"2345.00"}}</script>',
        http_status=200,
        tier_used=2,
    )

    _mark_blocked_html(result)

    assert result.success is True
    assert result.captcha_detected is False


def test_tier1_evidence_screenshot_discards_challenge_page():
    async def fake_scrape(*args, **kwargs):
        return ScrapeResult(
            url="https://www.walmart.com/ip/example",
            success=False,
            captcha_detected=True,
            screenshot_path="screenshots/challenge.png",
            http_status=200,
            tier_used=2,
        )

    with patch("workers.tasks.crawl.screenshot_scraper.scrape", side_effect=fake_scrape):
        assert (
            _capture_evidence_screenshot(
                "https://www.walmart.com/ip/example",
                "walmart.com",
                "US",
                MagicMock(),
            )
            is None
        )


def test_tier1_evidence_screenshot_keeps_clean_page():
    async def fake_scrape(*args, **kwargs):
        return ScrapeResult(
            url="https://www.walmart.com/ip/example",
            success=True,
            screenshot_path="screenshots/product.png",
            http_status=200,
            tier_used=2,
        )

    with patch("workers.tasks.crawl.screenshot_scraper.scrape", side_effect=fake_scrape):
        assert (
            _capture_evidence_screenshot(
                "https://www.walmart.com/ip/example",
                "walmart.com",
                "US",
                MagicMock(),
            )
            == "screenshots/product.png"
        )


def test_bound_crawl_task_updates_job_progress_once_on_normal_return():
    task_result = {"status": "error", "detail": "competitor_url not found"}
    with (
        patch("workers.tasks.crawl._process_crawl", return_value=task_result),
        patch("api.routers.jobs.update_job_progress") as update_progress,
    ):
        result = crawl_sku_competitor.run("sku-id", "url-id", "US", "job-id")

    assert result == task_result
    update_progress.assert_called_once_with("job-id")
