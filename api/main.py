"""PriceSync API entry point.

Fixes SEC-1: X-API-Key authentication on all routers except health.
Fixes SEC-2: explicit CORS origin list instead of wildcard.
"""

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

from api.config import settings
from api.routers import (
    alerts,
    health,
    jobs,
    ml,
    prices,
    proxy,
    schedules,
    screenshots,
    skus,
)

app = FastAPI(title="PriceSync API", version="0.1.0")

# SEC-2 fix: explicit origin list instead of ["*"]
_cors_origins = [
    origin.strip()
    for origin in (getattr(settings, "cors_origins", "") or "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,  # SEC-2: credentials=False with explicit origins
    allow_methods=["*"],
    allow_headers=["*"],
)

# SEC-1: API Key authentication
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(api_key: str | None = Security(_api_key_header)):
    """Validate X-API-Key header against settings.secret_key.

    Skipped when secret_key is the insecure default (dev/testing).
    """
    if settings.secret_key == "changeme_32_chars_minimum_here":
        # Dev mode — no key required
        return
    if not api_key or api_key != settings.secret_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


prefix = settings.api_prefix

# Health endpoint — no auth required
app.include_router(health.router, prefix=prefix)

# All other routers — API key required (SEC-1)
_auth_dep = [Depends(require_api_key)]
app.include_router(skus.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(prices.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(alerts.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(jobs.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(screenshots.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(ml.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(proxy.router, prefix=prefix, dependencies=_auth_dep)
app.include_router(schedules.router, prefix=prefix, dependencies=_auth_dep)
