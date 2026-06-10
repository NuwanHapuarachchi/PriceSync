from fastapi import APIRouter, HTTPException

from api.config import settings
from proxy.torch_client import TorchClient

router = APIRouter(prefix="/proxy", tags=["proxy"])


@router.get("/usage")
async def proxy_usage() -> dict:
    if not settings.torch_api_key:
        raise HTTPException(status_code=503, detail="Torch API key not configured")
    client = TorchClient()
    return await client.get_usage()
