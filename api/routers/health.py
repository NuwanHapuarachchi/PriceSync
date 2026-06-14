"""Health check endpoint.

Fixes OPS-2: deep health check with DB SELECT 1 + Redis ping.
Returns 503 with per-dependency status when services are unhealthy.
"""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from api.config import settings

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health")
def health_check() -> JSONResponse:
    """Deep health check — verifies DB and Redis connectivity."""
    checks: dict[str, str] = {}
    healthy = True

    # Check PostgreSQL
    try:
        from api.database import SessionLocal
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            checks["database"] = "ok"
        finally:
            db.close()
    except Exception as exc:
        logger.warning("Health check: database unhealthy — %s", exc)
        checks["database"] = "unhealthy"
        healthy = False

    # Check Redis
    try:
        import redis
        r = redis.from_url(settings.redis_url, socket_timeout=3)
        r.ping()
        checks["redis"] = "ok"
    except Exception as exc:
        logger.warning("Health check: redis unhealthy — %s", exc)
        checks["redis"] = "unhealthy"
        healthy = False

    status_code = 200 if healthy else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ok" if healthy else "unhealthy",
            "environment": settings.environment,
            "checks": checks,
        },
    )
