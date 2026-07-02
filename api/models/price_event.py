import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base


class PriceEvent(Base):
    __tablename__ = "price_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sku_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skus.id"))
    competitor_url_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("competitor_urls.id")
    )
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    # Quantity the `price` corresponds to (default 1 = unit price). Lets prices
    # scraped at different quantity breaks (e.g. distributor bulk pricing) be
    # compared on a like-for-like basis instead of mixing unit and bulk prices.
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    # Full quantity/price break table when the source page publishes one,
    # e.g. [{"quantity": 1, "price": 0.10}, {"quantity": 100, "price": 0.05}].
    price_breaks: Mapped[list | None] = mapped_column(JSONB)
    currency: Mapped[str | None] = mapped_column(Text)
    price_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    stock_status: Mapped[str | None] = mapped_column(Text)
    shipping_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    total_landed: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    geo: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    screenshot_s3: Mapped[str | None] = mapped_column(Text)
    tier_used: Mapped[int | None] = mapped_column(SmallInteger)
    proxy_type: Mapped[str | None] = mapped_column(Text)
    scraped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    sku = relationship("Sku", back_populates="price_events")
