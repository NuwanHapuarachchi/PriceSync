from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class RequestLog(Base):
    __tablename__ = "request_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sku_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skus.id"))
    competitor_url_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("competitor_urls.id")
    )
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    page_type: Mapped[int | None] = mapped_column(SmallInteger)
    proxy_type: Mapped[str | None] = mapped_column(Text)
    geo_country_code: Mapped[str | None] = mapped_column(Text)
    session_id: Mapped[str | None] = mapped_column(Text)
    session_request_n: Mapped[int | None] = mapped_column(Integer)
    session_age_minutes: Mapped[Decimal | None] = mapped_column(Numeric)
    http_status: Mapped[int | None] = mapped_column(SmallInteger)
    captcha_signal: Mapped[bool] = mapped_column(Boolean, default=False)
    load_time_ms: Mapped[int | None] = mapped_column(Integer)
    response_size_bytes: Mapped[int | None] = mapped_column(Integer)
    extraction_success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_type: Mapped[str | None] = mapped_column(Text)
    tier_used: Mapped[int | None] = mapped_column(SmallInteger)
    exit_ip: Mapped[str | None] = mapped_column(Text)  # proxy exit IP (best-effort)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
