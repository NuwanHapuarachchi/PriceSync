from datetime import UTC, datetime
from decimal import Decimal

from api.routers.ml import _classify_failure, risk_scores, routing_history


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self._rows


class _FakeDb:
    def __init__(self, rows):
        self.rows = rows
        self.params = None
        self.statement = None

    def execute(self, statement, params=None):
        self.statement = str(statement)
        self.params = params
        return _FakeResult(self.rows)


def test_risk_scores_casts_decimal_values():
    db = _FakeDb([
        {"domain": "example.com", "block_rate": Decimal("0.25"), "sample_size": 4},
    ])

    rows = risk_scores(db)

    assert rows == [{"domain": "example.com", "block_rate": 0.25, "sample_size": 4}]


def test_routing_history_returns_backfilled_request_metadata():
    created_at = datetime(2026, 6, 19, 8, 30, tzinfo=UTC)
    db = _FakeDb([
        {
            "id": 12,
            "block_risk": Decimal("0.6470"),
            "action": "switch_isp",
            "proxy_type": "isp_sticky",
            "model_version": "mvp-0.1",
            "created_at": created_at,
            "domain": "amazon.com",
            "geo_country_code": "US",
            "tier_used": 2,
            "http_status": 200,
            "captcha_signal": False,
            "exit_ip": "203.0.113.10",
            "extraction_success": True,
            "error_type": None,
        },
    ])

    rows = routing_history(db, limit=5)

    assert db.params == {"limit": 5}
    assert "LEFT JOIN LATERAL" in db.statement
    assert rows == [
        {
            "id": "12",
            "block_risk": 0.647,
            "action": "switch_isp",
            "proxy_type": "isp_sticky",
            "model_version": "mvp-0.1",
            "created_at": created_at.isoformat(),
            "domain": "amazon.com",
            "country": "US",
            "tier_used": 2,
            "http_status": 200,
            "captcha": False,
            "exit_ip": "203.0.113.10",
            "success": True,
            "error_type": None,
            "failure_owner": "ok",
            "failure_reason": "scrape succeeded",
        },
    ]


def test_classify_failure_distinguishes_common_failure_sources():
    assert _classify_failure(False, "captcha", 200, True, "203.0.113.10") == (
        "target_block",
        "site anti-bot or captcha",
    )
    assert _classify_failure(False, "proxy_auth", None, False, None) == (
        "proxy",
        "proxy authentication failed",
    )
    assert _classify_failure(False, "connection_error", None, False, None) == (
        "proxy_or_network",
        "connection error before HTTP response",
    )
    assert _classify_failure(False, "unknown", 200, False, "203.0.113.10") == (
        "our_side",
        "page loaded but no price extracted",
    )
    assert _classify_failure(False, "protocol_error", None, False, None) == (
        "target_or_browser",
        "HTTP/2 or browser protocol failure",
    )
    assert _classify_failure(False, "unknown", None, False, None) == (
        "scraper_or_network",
        "no HTTP response and no classified error",
    )
