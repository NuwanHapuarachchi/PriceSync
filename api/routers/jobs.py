"""Jobs router — trigger crawl jobs and track their status.

Fixes OPS-1: Redis-backed job status with progress counters instead of in-memory dict.
Works correctly across multiple uvicorn workers and survives restarts.
"""

import time
import uuid

import redis
from fastapi import APIRouter, HTTPException

from api.config import settings
from api.dependencies import DbSession
from api.models.competitor_url import CompetitorUrl
from api.schemas.job import JobStatus, JobTriggerRequest
from sqlalchemy import select

router = APIRouter(prefix="/jobs", tags=["jobs"])

# Module-level Redis client (hoisted from per-request creation)
_redis: redis.Redis | None = None

JOB_TTL = 86400  # 24 hours


def _get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


def _job_key(job_id: str) -> str:
    return f"pricesync:job:{job_id}"


def update_job_progress(job_id: str) -> None:
    """Called by crawl tasks to increment the done counter."""
    r = _get_redis()
    key = _job_key(job_id)
    if r.exists(key):
        done = r.hincrby(key, "tasks_done", 1)
        total = int(r.hget(key, "tasks_total") or 0)
        if total > 0 and done >= total:
            r.hset(key, "status", "completed")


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

    pairs = list(pairs)
    tasks = len(pairs)

    # Create the progress record before publishing tasks. A worker can otherwise
    # finish before this key exists and its completion update is lost.
    r = _get_redis()
    key = _job_key(job_id)
    created_at = time.time()
    initial_status = "completed" if tasks == 0 else "enqueued"
    r.hset(key, mapping={
        "status": initial_status,
        "tasks_total": str(tasks),
        "tasks_done": "0",
        "created_at": str(created_at),
    })
    r.expire(key, JOB_TTL)

    # Track in recent jobs list
    r.lpush("pricesync:recent_jobs", job_id)
    r.ltrim("pricesync:recent_jobs", 0, 99)

    try:
        for sku_id, competitor_url_id, geo in pairs:
            crawl_sku_competitor.delay(
                str(sku_id), str(competitor_url_id), geo or "US", job_id
            )
    except Exception:
        r.hset(key, "status", "failed")
        raise

    return JobStatus(
        job_id=job_id,
        status=initial_status,
        tasks_enqueued=tasks,
        created_at=created_at,
    )


@router.get("", response_model=list[JobStatus])
def get_recent_jobs(limit: int = 50) -> list[JobStatus]:
    r = _get_redis()
    job_ids = r.lrange("pricesync:recent_jobs", 0, limit - 1)
    jobs = []
    for job_id in job_ids:
        key = _job_key(job_id)
        info = r.hgetall(key)
        if not info:
            continue
        tasks_total = int(info.get("tasks_total", 0))
        tasks_done = int(info.get("tasks_done", 0))
        status = info.get("status", "unknown")
        created_at_val = info.get("created_at")
        created_at = float(created_at_val) if created_at_val else None

        if status != "completed" and tasks_total > 0 and tasks_done > 0:
            status = "in_progress"

        jobs.append(
            JobStatus(
                job_id=job_id,
                status=status,
                tasks_enqueued=tasks_total,
                tasks_done=tasks_done,
                created_at=created_at,
            )
        )
    return jobs


@router.get("/{job_id}", response_model=JobStatus)
def get_job_status(job_id: str) -> JobStatus:
    r = _get_redis()
    key = _job_key(job_id)
    info = r.hgetall(key)
    if not info:
        raise HTTPException(status_code=404, detail="Job not found")

    tasks_total = int(info.get("tasks_total", 0))
    tasks_done = int(info.get("tasks_done", 0))
    status = info.get("status", "unknown")
    created_at_val = info.get("created_at")
    created_at = float(created_at_val) if created_at_val else None

    # Derive status from progress
    if status != "completed" and tasks_total > 0 and tasks_done > 0:
        status = "in_progress"

    return JobStatus(
        job_id=job_id,
        status=status,
        tasks_enqueued=tasks_total,
        tasks_done=tasks_done,
        created_at=created_at,
    )

