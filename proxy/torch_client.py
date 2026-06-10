import httpx

from api.config import settings


class TorchClient:
    BASE_URL = "https://api.torchlabs.xyz/v1"

    def __init__(self) -> None:
        self.headers = {"Authorization": f"Bearer {settings.torch_api_key}"}

    async def get_usage(self) -> dict:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(f"{self.BASE_URL}/usage", headers=self.headers)
            response.raise_for_status()
            return response.json()

    async def get_remaining_gb(self) -> float:
        usage = await self.get_usage()
        return float(usage.get("remaining_gb", 0.0))
