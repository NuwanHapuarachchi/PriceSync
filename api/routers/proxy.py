"""Proxy status router.

Exposes the live state of the proxy credential pool (which sub-users are active,
their expiry / remaining data) so the dashboard can show real proxy health instead
of mock numbers. Never returns passwords.
"""

import logging

import redis
from fastapi import APIRouter, HTTPException, status

from api.config import settings
from proxy.credential_manager import CredentialManager

router = APIRouter(prefix="/proxy", tags=["proxy"])
logger = logging.getLogger(__name__)

_redis_client: redis.Redis | None = None


def _manager() -> CredentialManager:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url)
    return CredentialManager(_redis_client)


@router.get("/credentials")
def proxy_credentials() -> dict:
    """Current provisioned proxy sub-users (residential + ISP), masked."""
    try:
        credentials = _manager().status()
    except redis.RedisError as exc:
        logger.warning("Proxy credential status unavailable: Redis is unhealthy: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Proxy credential status is temporarily unavailable",
        ) from exc
    return {
        "auto_provision": settings.torch_auto_provision,
        "api_key_configured": bool(settings.torch_api_key),
        "credentials": credentials,
    }


@router.get("/usage")
def proxy_usage() -> dict:
    """Alias kept for the dashboard — returns credential pool status."""
    return proxy_credentials()


@router.post("/credentials/refresh")
def refresh_proxy_credentials() -> dict:
    """Force a credential pool refresh/provisioning pass."""
    result = _manager().refresh_all()
    logger.info("Manual proxy credential refresh: %s", result)
    return {
        "auto_provision": settings.torch_auto_provision,
        "api_key_configured": bool(settings.torch_api_key),
        "result": result,
        "credentials": _manager().status(),
    }
