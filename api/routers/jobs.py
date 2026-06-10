import uuid

from fastapi import APIRouter, HTTPException

from api.dependencies import DbSession
from api.models.competitor_url import CompetitorUrl
from api.models.sku import Sku
from api.schemas.job import JobStatus, JobTriggerRequest
from sqlalchemy import select

router = APIRouter(prefix="/jobs", tags=["jobs"])

# In-memory job status for MVP (production: Redis/DB)
_job_status: dict[str, dict] = {}


@router.post("/trigger", response_model=JobStatus)
def trigger_jobs(payload: JobTriggerRequest, db: DbSession) -> JobStatus:
    from workers.tasks.crawl import crawl_sku_competitor

    job_id = str(uuid.uuid4())
    tasks = 0

    if payload.all_active:
        pairs = db.execute(
            select(CompetitorUrl.sku_id, CompetitorUrl.id, CompetitorUrl.geo).where(
                CompetitorUrl.active.is_(True)
            )
        ).all()
    elif payload.sku_ids:
        pairs = db.execute(
            select(CompetitorUrl.sku_id, CompetitorUrl.id, CompetitorUrl.geo).where(
                CompetitorUrl.sku_id.in_(payload.sku_ids),
                CompetitorUrl.active.is_(True),
            )
        ).all()
    else:
        raise HTTPException(status_code=400, detail="Provide sku_ids or set all_active=true")

    for sku_id, competitor_url_id, geo in pairs:
        crawl_sku_competitor.delay(str(sku_id), str(competitor_url_id), geo or "US")
        tasks += 1

    _job_status[job_id] = {"status": "enqueued", "tasks": tasks}
    return JobStatus(job_id=job_id, status="enqueued", tasks_enqueued=tasks)


@router.get("/{job_id}", response_model=JobStatus)
def get_job_status(job_id: str) -> JobStatus:
    info = _job_status.get(job_id)
    if not info:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobStatus(
        job_id=job_id,
        status=info["status"],
        tasks_enqueued=info.get("tasks", 0),
    )
