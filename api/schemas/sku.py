from datetime import datetime
from decimal import Decimal
from ipaddress import ip_address
from urllib.parse import urlparse
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CompetitorUrlCreate(BaseModel):
    domain: str
    url: str
    geo: str | None = "US"

    @field_validator("url")
    @classmethod
    def validate_url_safe(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Only http and https URLs are allowed")
        hostname = parsed.hostname or ""
        # Block internal/private IPs to prevent SSRF
        try:
            ip = ip_address(hostname)
            if ip.is_private or ip.is_loopback or ip.is_reserved:
                raise ValueError("Internal/private IP addresses are not allowed")
        except ValueError as exc:
            if "Internal" in str(exc) or "private" in str(exc):
                raise
            # hostname is a domain name, not an IP — that's fine
        if not hostname:
            raise ValueError("URL must have a valid hostname")
        return v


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
    our_price: float | None = None  # CORR-1: add our_price for real undercut detection
    target_geos: list[str] = Field(default_factory=lambda: ["US"])
    competitor_urls: list[CompetitorUrlCreate] = Field(default_factory=list)


class CompetitorUrlUpdate(BaseModel):
    """Partial update for a single competitor URL."""
    url: str | None = None
    geo: str | None = None
    active: bool | None = None

    @field_validator("url")
    @classmethod
    def validate_url_safe(cls, v: str | None) -> str | None:
        if v is None:
            return v
        parsed = urlparse(v)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Only http and https URLs are allowed")
        hostname = parsed.hostname or ""
        # Block internal/private IPs to prevent SSRF (mirrors CompetitorUrlCreate)
        try:
            ip = ip_address(hostname)
            if ip.is_private or ip.is_loopback or ip.is_reserved:
                raise ValueError("Internal/private IP addresses are not allowed")
        except ValueError as exc:
            if "Internal" in str(exc) or "private" in str(exc):
                raise
        if not hostname:
            raise ValueError("URL must have a valid hostname")
        return v


class SkuUpdate(BaseModel):
    """Schema for updating a SKU (partial update)."""
    internal_sku: str | None = None
    product_name: str | None = None
    our_price: float | None = None
    target_geos: list[str] | None = None


class SkuRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    internal_sku: str
    product_name: str | None
    our_price: float | None = None  # CORR-1
    target_geos: list[str] | None
    created_at: datetime
    competitor_urls: list[CompetitorUrlRead] = Field(default_factory=list)


# SS-6/F-1 fix: use float instead of Decimal for all money fields
# so Pydantic v2 serializes them as JSON numbers, not strings.
class CompetitorPriceSummary(BaseModel):
    domain: str
    url: str
    price: float | None = None
    currency: str | None = None
    stock_status: str | None = None
    shipping_cost: float | None = None
    total_landed: float | None = None
    geo: str | None = None
    confidence: float | None = None
    screenshot_url: str | None = None
    price_event_id: str | None = None  # Expose for evidence tab (F-11)
    scraped_at: datetime | None = None
    tier_used: int | None = None
    proxy_type: str | None = None


class SkuWithPrices(BaseModel):
    sku_id: UUID
    internal_sku: str
    product_name: str | None = None
    our_price: float | None = None  # CORR-1
    target_geos: list[str] | None = None
    competitors: list[CompetitorPriceSummary] = Field(default_factory=list)
