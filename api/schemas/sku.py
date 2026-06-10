from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CompetitorUrlCreate(BaseModel):
    domain: str
    url: str
    geo: str | None = "US"


class CompetitorUrlRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    domain: str
    url: str
    geo: str | None
    active: bool


class SkuCreate(BaseModel):
    internal_sku: str
    product_name: str | None = None
    target_geos: list[str] = Field(default_factory=lambda: ["US"])
    competitor_urls: list[CompetitorUrlCreate] = Field(default_factory=list)


class SkuRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    internal_sku: str
    product_name: str | None
    target_geos: list[str] | None
    created_at: datetime
    competitor_urls: list[CompetitorUrlRead] = Field(default_factory=list)


class CompetitorPriceSummary(BaseModel):
    domain: str
    url: str
    price: Decimal | None = None
    currency: str | None = None
    stock_status: str | None = None
    shipping_cost: Decimal | None = None
    total_landed: Decimal | None = None
    geo: str | None = None
    confidence: Decimal | None = None
    screenshot_url: str | None = None
    scraped_at: datetime | None = None
    tier_used: int | None = None
    proxy_type: str | None = None


class SkuWithPrices(BaseModel):
    sku_id: UUID
    internal_sku: str
    product_name: str | None = None
    competitors: list[CompetitorPriceSummary] = Field(default_factory=list)
