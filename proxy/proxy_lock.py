"""Serializes access to the single-IP Torch ISP proxy gateway.

Torch ISP sub-users are typically provisioned for one concurrent connection
(TORCH_ISP_PROXY_AMOUNT=1 by default). Celery workers run at --concurrency=2+,
so two isp_sticky scrapes can hit that one IP at the same time; Torch rejects
the second connection, which surfaces to us as a proxy auth failure even
though the credentials are correct. This lock ensures only one isp_sticky
request is in flight at a time, across all workers sharing the same Redis.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time

import redis

from api.config import settings

logger = logging.getLogger(__name__)

LOCK_KEY = "proxy_lock:isp"
LOCK_TTL_SECONDS = 45  # safety net if a worker dies mid-request, so the lock self-clears
ACQUIRE_TIMEOUT_SECONDS = 40  # give up and proceed unlocked rather than hang forever
POLL_INTERVAL_SECONDS = 0.5

_RELEASE_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""

_redis_client: redis.Redis | None = None


def _get_redis_client() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url)
    return _redis_client


async def acquire_isp_lock() -> str | None:
    """Block (async) until the ISP proxy lock is free, or give up after a timeout.

    Returns the lock token to pass to `release_isp_lock`, or None if the
    acquire timed out — callers should proceed without the lock rather than
    stall the pipeline forever.
    """
    client = _get_redis_client()
    token = secrets.token_hex(8)
    deadline = time.time() + ACQUIRE_TIMEOUT_SECONDS
    while time.time() < deadline:
        try:
            if client.set(LOCK_KEY, token, nx=True, ex=LOCK_TTL_SECONDS):
                return token
        except redis.RedisError:
            logger.warning("ISP proxy lock unavailable (Redis error) — proceeding unlocked", exc_info=True)
            return None
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
    logger.warning("Timed out waiting for ISP proxy lock — proceeding without it")
    return None


def release_isp_lock(token: str | None) -> None:
    if not token:
        return
    try:
        _get_redis_client().eval(_RELEASE_SCRIPT, 1, LOCK_KEY, token)
    except redis.RedisError:
        logger.debug("Failed to release ISP proxy lock cleanly", exc_info=True)
