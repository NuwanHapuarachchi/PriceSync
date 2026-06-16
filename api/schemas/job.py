from uuid import UUID

from pydantic import BaseModel, Field


class JobTriggerRequest(BaseModel):
    sku_ids: list[UUID] = Field(default_factory=list)
    all_active: bool = False


class JobStatus(BaseModel):
    job_id: str
    status: str
    message: str | None = None
    tasks_enqueued: int = 0
    tasks_done: int = 0
    created_at: float | None = None

