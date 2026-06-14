from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

# SS-6/F-1 fix: Pydantic v2 serializes Decimal as JSON strings by default.
# Using float for money fields ensures frontend receives numeric JSON values.


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku_id: UUID
    alert_type: str
    domain: str | None
    our_price: float | None
    competitor_price: float | None
    diff_pct: float | None
    dismissed: bool
    created_at: datetime


class AlertDismiss(BaseModel):
    dismissed: bool = True
