"""Tests for proxy.session_manager — Redis-backed sticky session lifecycle."""

import json
import time
from unittest.mock import MagicMock

from proxy.session_manager import SessionManager


def _make_manager() -> tuple[SessionManager, MagicMock]:
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    return SessionManager(mock_redis), mock_redis


class TestGetOrCreate:
    def test_creates_new_session(self):
        mgr, mock_redis = _make_manager()
        mock_redis.set.return_value = True  # SET NX succeeded
        session = mgr.get_or_create("newegg.com", "US", "user", "pass")
        assert "session_id" in session
        assert len(session["session_id"]) == 8
        assert session["request_count"] == 0
        assert session["domain"] == "newegg.com"
        assert session["geo"] == "US"
        mock_redis.set.assert_called_once()

    def test_reuses_valid_session(self):
        mgr, mock_redis = _make_manager()
        existing = {
            "session_id": "abc12345",
            "created_at": time.time(),
            "request_count": 5,
            "domain": "newegg.com",
            "geo": "US",
        }
        mock_redis.get.return_value = json.dumps(existing).encode()
        session = mgr.get_or_create("newegg.com", "US", "user", "pass")
        assert session["session_id"] == "abc12345"
        assert session["request_count"] == 5

    def test_creates_new_when_max_requests_exceeded(self):
        mgr, mock_redis = _make_manager()
        existing = {
            "session_id": "old12345",
            "created_at": time.time(),
            "request_count": 50,  # == SESSION_MAX_REQUESTS
            "domain": "newegg.com",
            "geo": "US",
        }
        mock_redis.get.return_value = json.dumps(existing).encode()
        mock_redis.set.return_value = True
        session = mgr.get_or_create("newegg.com", "US", "user", "pass")
        assert session["session_id"] != "old12345"
        assert session["request_count"] == 0

    def test_creates_new_when_session_expired(self):
        mgr, mock_redis = _make_manager()
        existing = {
            "session_id": "old12345",
            "created_at": time.time() - 3700,  # > 60 min
            "request_count": 5,
            "domain": "newegg.com",
            "geo": "US",
        }
        mock_redis.get.return_value = json.dumps(existing).encode()
        mock_redis.set.return_value = True
        session = mgr.get_or_create("newegg.com", "US", "user", "pass")
        assert session["session_id"] != "old12345"


class TestIncrement:
    def test_increments_request_count_via_eval(self):
        mgr, mock_redis = _make_manager()
        mgr.increment("newegg.com", "US")
        mock_redis.eval.assert_called_once()
        assert "proxy_session:newegg.com:US" in mock_redis.eval.call_args[0]

    def test_fallback_increment_when_eval_fails(self):
        import redis
        mgr, mock_redis = _make_manager()
        mock_redis.eval.side_effect = redis.RedisError("Lua error")
        existing = {
            "session_id": "abc12345",
            "created_at": time.time(),
            "request_count": 5,
            "domain": "newegg.com",
            "geo": "US",
        }
        mock_redis.get.return_value = json.dumps(existing).encode()
        mock_redis.ttl.return_value = 3000
        mgr.increment("newegg.com", "US")
        mock_redis.setex.assert_called_once()
        updated = json.loads(mock_redis.setex.call_args[0][2])
        assert updated["request_count"] == 6


class TestRetire:
    def test_deletes_session_key(self):
        mgr, mock_redis = _make_manager()
        mgr.retire("newegg.com", "US")
        mock_redis.delete.assert_called_once_with("proxy_session:newegg.com:US")


class TestKeyFormat:
    def test_key_includes_domain_and_geo(self):
        mgr, _ = _make_manager()
        assert mgr._key("example.com", "GB") == "proxy_session:example.com:GB"
