from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PriceEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku_id: UUID
    domain: str
    url: str
    price: Decimal | None
    currency: str | None
    price_usd: Decimal | None
    stock_status: str | None
    shipping_cost: Decimal | None
    total_landed: Decimal | None
    geo: str | None
    confidence: Decimal | None
    tier_used: int | None
    proxy_type: str | None
    scraped_at: datetime
