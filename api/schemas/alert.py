from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku_id: UUID
    alert_type: str
    domain: str | None
    our_price: Decimal | None
    competitor_price: Decimal | None
    diff_pct: Decimal | None
    dismissed: bool
    created_at: datetime


class AlertDismiss(BaseModel):
    dismissed: bool = True
