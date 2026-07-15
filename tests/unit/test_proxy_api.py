"""Unit tests for the proxy status API's dependency-failure behavior."""

import redis
from fastapi import HTTPException
import pytest

from api.routers import proxy as proxy_router


class _UnavailableManager:
    def status(self):
        raise redis.ConnectionError("redis unavailable")


def test_proxy_credentials_returns_503_when_redis_is_unavailable(monkeypatch):
    monkeypatch.setattr(proxy_router, "_manager", lambda: _UnavailableManager())

    with pytest.raises(HTTPException) as exc_info:
        proxy_router.proxy_credentials()

    assert exc_info.value.status_code == 503
    assert "temporarily unavailable" in str(exc_info.value.detail)
