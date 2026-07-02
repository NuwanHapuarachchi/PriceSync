"""PriceEventRead schema.

Fixes SS-6/F-1: uses float for all money fields so Pydantic v2 serializes
them as JSON numbers instead of strings.
"""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PriceEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku_id: UUID
    domain: str
    url: str
    price: float | None
    quantity: float | None
    price_breaks: list[dict] | None
    currency: str | None
    price_usd: float | None
    stock_status: str | None
    shipping_cost: float | None
    total_landed: float | None
    geo: str | None
    confidence: float | None
    tier_used: int | None
    proxy_type: str | None
    scraped_at: datetime
