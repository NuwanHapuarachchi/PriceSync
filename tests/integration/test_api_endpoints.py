"""Integration tests for API endpoints using FastAPI TestClient.

Tests that require a database connection are marked with @pytest.mark.db
and will be skipped if PostgreSQL is not available.
"""

import pytest
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def _db_available() -> bool:
    """Check if the database is reachable."""
    try:
        response = client.get("/api/v1/skus")
        return response.status_code != 500
    except Exception:
        return False


db_required = pytest.mark.skipif(not _db_available(), reason="PostgreSQL not available")


def _services_available() -> bool:
    """Return true only when the API's PostgreSQL and Redis dependencies are healthy."""
    try:
        return client.get("/api/v1/health").status_code == 200
    except Exception:
        return False


services_required = pytest.mark.skipif(
    not _services_available(), reason="PostgreSQL and Redis are not available"
)


@services_required
class TestHealthEndpoint:
    def test_health_returns_200(self):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


@db_required
class TestSkuEndpoints:
    def test_list_skus_returns_200(self):
        response = client.get("/api/v1/skus")
        assert response.status_code == 200
        assert isinstance(response.json(), list)


@db_required
class TestAlertEndpoints:
    def test_list_alerts_returns_200(self):
        response = client.get("/api/v1/alerts")
        assert response.status_code == 200
        assert isinstance(response.json(), list)


@db_required
class TestPriceEndpoints:
    def test_latest_prices_returns_200(self):
        response = client.get("/api/v1/prices/latest")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_price_history_invalid_sku_returns_404(self):
        response = client.get("/api/v1/prices/00000000-0000-0000-0000-000000000000/history")
        assert response.status_code == 404


@db_required
class TestJobEndpoints:
    def test_get_job_not_found(self):
        response = client.get("/api/v1/jobs/nonexistent-id")
        assert response.status_code == 404

    def test_trigger_requires_payload(self):
        response = client.post("/api/v1/jobs/trigger", json={})
        assert response.status_code == 400


@db_required
class TestScreenshotEndpoints:
    def test_screenshot_not_found(self):
        response = client.get("/api/v1/screenshots/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404


@db_required
class TestMlEndpoints:
    def test_risk_scores_returns_200(self):
        response = client.get("/api/v1/ml/risk-scores")
        assert response.status_code == 200

    def test_routing_history_returns_200(self):
        response = client.get("/api/v1/ml/routing-history")
        assert response.status_code == 200


@services_required
class TestProxyEndpoints:
    def test_proxy_usage_reports_disabled_auto_provisioning(self):
        response = client.get("/api/v1/proxy/usage")
        assert response.status_code == 200
        assert response.json()["auto_provision"] is False


@db_required
class TestSkuDeleteEndpoint:
    def test_delete_nonexistent_sku(self):
        response = client.delete("/api/v1/skus/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404


@db_required
class TestSkuUrlEndpoints:
    def test_add_url_to_nonexistent_sku(self):
        response = client.post(
            "/api/v1/skus/00000000-0000-0000-0000-000000000000/urls",
            json={"domain": "newegg.com", "url": "https://www.newegg.com/product/123"},
        )
        assert response.status_code == 404

    def test_list_urls_for_nonexistent_sku(self):
        response = client.get("/api/v1/skus/00000000-0000-0000-0000-000000000000/urls")
        assert response.status_code == 404
