import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, model_validator

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class ScheduleCreate(BaseModel):
    name: str
    sku_id: UUID | None = None  # None = all active SKUs
    geo: str | None = None
    frequency_type: Literal["interval", "daily"] = "interval"
    interval_minutes: int | None = None
    time_of_day: str | None = None
    enabled: bool = True

    @model_validator(mode="after")
    def _check(self) -> "ScheduleCreate":
        if not self.name.strip():
            raise ValueError("name is required")
        if self.frequency_type == "interval":
            if not self.interval_minutes or self.interval_minutes < 5:
                raise ValueError("interval_minutes must be at least 5 for interval schedules")
        else:
            if not self.time_of_day or not _HHMM.match(self.time_of_day):
                raise ValueError("time_of_day must be HH:MM (24h, UTC) for daily schedules")
        return self


class ScheduleUpdate(BaseModel):
    name: str | None = None
    geo: str | None = None
    frequency_type: Literal["interval", "daily"] | None = None
    interval_minutes: int | None = None
    time_of_day: str | None = None
    enabled: bool | None = None


class ScheduleRead(BaseModel):
    id: UUID
    name: str
    sku_id: UUID | None
    geo: str | None
    frequency_type: str
    interval_minutes: int | None
    time_of_day: str | None
    enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}
