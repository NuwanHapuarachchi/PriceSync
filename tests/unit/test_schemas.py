"""Tests for Pydantic schemas — validation rules and serialization."""

import pytest
from pydantic import ValidationError

from api.schemas.alert import AlertDismiss, AlertRead
from api.schemas.job import JobStatus, JobTriggerRequest
from api.schemas.price import PriceEventRead
from api.schemas.sku import CompetitorUrlCreate, SkuCreate, SkuRead, SkuWithPrices


class TestCompetitorUrlCreate:
    def test_valid_url(self):
        url = CompetitorUrlCreate(
            domain="newegg.com",
            url="https://www.newegg.com/product/123",
        )
        assert url.domain == "newegg.com"
        assert url.geo == "US"  # default

    def test_custom_geo(self):
        url = CompetitorUrlCreate(
            domain="amazon.co.uk",
            url="https://www.amazon.co.uk/dp/B123",
            geo="GB",
        )
        assert url.geo == "GB"

    def test_rejects_non_http_url(self):
        with pytest.raises(ValidationError, match="http"):
            CompetitorUrlCreate(
                domain="evil.com",
                url="ftp://evil.com/data",
            )

    def test_rejects_internal_ip(self):
        with pytest.raises(ValidationError, match="Internal|private"):
            CompetitorUrlCreate(
                domain="internal",
                url="http://192.168.1.1/admin",
            )

    def test_rejects_localhost(self):
        with pytest.raises(ValidationError, match="Internal|private"):
            CompetitorUrlCreate(
                domain="localhost",
                url="http://127.0.0.1:8000/api",
            )

    def test_allows_public_ip(self):
        url = CompetitorUrlCreate(
            domain="example.com",
            url="http://93.184.216.34/page",
        )
        assert url.url == "http://93.184.216.34/page"


class TestSkuCreate:
    def test_minimal_sku(self):
        sku = SkuCreate(internal_sku="RTX-4090")
        assert sku.internal_sku == "RTX-4090"
        assert sku.target_geos == ["US"]
        assert sku.competitor_urls == []

    def test_with_competitor_urls(self):
        sku = SkuCreate(
            internal_sku="RTX-4090",
            product_name="NVIDIA RTX 4090",
            competitor_urls=[
                CompetitorUrlCreate(
                    domain="newegg.com",
                    url="https://www.newegg.com/product/123",
                )
            ],
        )
        assert len(sku.competitor_urls) == 1


class TestJobTriggerRequest:
    def test_all_active(self):
        req = JobTriggerRequest(all_active=True)
        assert req.all_active is True
        assert req.sku_ids == []

    def test_with_sku_ids(self):
        req = JobTriggerRequest(
            sku_ids=["3fa85f64-5717-4562-b3fc-2c963f66afa6"]
        )
        assert len(req.sku_ids) == 1


class TestJobStatus:
    def test_basic(self):
        status = JobStatus(job_id="abc-123", status="enqueued", tasks_enqueued=5)
        assert status.tasks_enqueued == 5


class TestAlertDismiss:
    def test_default_true(self):
        dismiss = AlertDismiss()
        assert dismiss.dismissed is True

    def test_explicit_false(self):
        dismiss = AlertDismiss(dismissed=False)
        assert dismiss.dismissed is False
