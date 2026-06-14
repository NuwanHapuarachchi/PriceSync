"""Celery task: keep proxy credentials provisioned and renewed.

Runs on a schedule (see celeryconfig beat_schedule). It provisions sub-users the
first time and renews them (extend / top-up) before they expire or run dry, so the
hot scraping path always finds healthy credentials already waiting in Redis.

No-op when TORCH_AUTO_PROVISION is off — safe to leave scheduled.
"""

import logging

import redis

from api.config import settings
from proxy.credential_manager import CredentialManager
from workers import celery_app

logger = logging.getLogger(__name__)

_redis_client: redis.Redis | None = None


def _get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url)
    return _redis_client


@celery_app.task(name="workers.tasks.proxy_credentials.refresh_proxy_credentials")
def refresh_proxy_credentials() -> dict:
    manager = CredentialManager(_get_redis())
    result = manager.refresh_all()
    logger.info("Proxy credential refresh: %s", result)
    return result
