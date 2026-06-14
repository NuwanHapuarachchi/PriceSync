from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, DateTime, ForeignKey, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from api.database import Base


class MlRoutingDecision(Base):
    __tablename__ = "ml_routing_decisions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    request_log_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("request_logs.id"))
    block_risk: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    action: Mapped[str | None] = mapped_column(Text)
    proxy_type: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
