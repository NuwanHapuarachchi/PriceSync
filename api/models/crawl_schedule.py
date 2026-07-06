"""Crawl schedule — user-defined recurring crawl jobs.

A schedule fires on a cadence (interval or daily-at-time) and enqueues crawls for
either all active SKUs (sku_id NULL) or one specific SKU. A per-minute Celery beat
task (workers/tasks/schedules.py) processes due schedules.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class CrawlSchedule(Base):
    __tablename__ = "crawl_schedules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    # NULL sku_id = "all active SKUs"
    sku_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skus.id", ondelete="CASCADE"), nullable=True
    )
    geo: Mapped[str | None] = mapped_column(Text)
    frequency_type: Mapped[str] = mapped_column(Text, nullable=False)  # "interval" | "daily"
    interval_minutes: Mapped[int | None] = mapped_column(Integer)  # for "interval"
    time_of_day: Mapped[str | None] = mapped_column(Text)  # "HH:MM" (UTC), for "daily"
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
