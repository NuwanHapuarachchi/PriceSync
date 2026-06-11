"""Proxy usage router.

Fixes Low: wraps Torch API errors as 502 instead of propagating raw 500s.
"""

import logging

import httpx
from fastapi import APIRouter, HTTPException

from api.config import settings
from proxy.torch_client import TorchClient

router = APIRouter(prefix="/proxy", tags=["proxy"])
logger = logging.getLogger(__name__)


@router.get("/usage")
async def proxy_usage() -> dict:
    if not settings.torch_api_key:
        raise HTTPException(status_code=503, detail="Torch API key not configured")
    try:
        client = TorchClient()
        return await client.get_usage()
    except httpx.HTTPError as exc:
        logger.warning("Torch API usage request failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=502,
            detail="Torch API temporarily unavailable",
        ) from exc
