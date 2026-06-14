"""SKU model — core entity for tracked products.

Fixes CORR-1: adds our_price for real undercut detection.
Fixes BUG-1/CON-1: cascade delete-orphan on price_events and alerts.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ARRAY, DateTime, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api.database import Base


class Sku(Base):
    __tablename__ = "skus"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    internal_sku: Mapped[str] = mapped_column(Text, nullable=False)
    product_name: Mapped[str | None] = mapped_column(Text)
    our_price: Mapped[Decimal | None] = mapped_column(Numeric, nullable=True)  # CORR-1
    target_geos: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    competitor_urls = relationship("CompetitorUrl", back_populates="sku", cascade="all, delete-orphan")
    # BUG-1 fix: cascade delete-orphan so deleting a SKU doesn't leave orphaned rows
    price_events = relationship("PriceEvent", back_populates="sku", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="sku", cascade="all, delete-orphan")
