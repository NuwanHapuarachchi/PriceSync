"""Crawl schedules router — CRUD + run-now for recurring crawl jobs."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from api.dependencies import DbSession
from api.models.crawl_schedule import CrawlSchedule
from api.schemas.schedule import ScheduleCreate, ScheduleRead, ScheduleUpdate
from api.services.schedule_service import compute_next_run, enqueue_schedule_crawls

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.get("", response_model=list[ScheduleRead])
def list_schedules(db: DbSession) -> list[CrawlSchedule]:
    return list(
        db.scalars(select(CrawlSchedule).order_by(CrawlSchedule.created_at.desc())).all()
    )


@router.post("", response_model=ScheduleRead, status_code=status.HTTP_201_CREATED)
def create_schedule(payload: ScheduleCreate, db: DbSession) -> CrawlSchedule:
    schedule = CrawlSchedule(
        name=payload.name.strip(),
        sku_id=payload.sku_id,
        geo=(payload.geo or None),
        frequency_type=payload.frequency_type,
        interval_minutes=payload.interval_minutes,
        time_of_day=payload.time_of_day,
        enabled=payload.enabled,
    )
    schedule.next_run_at = compute_next_run(
        schedule.frequency_type, schedule.interval_minutes, schedule.time_of_day
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


@router.patch("/{schedule_id}", response_model=ScheduleRead)
def update_schedule(schedule_id: UUID, payload: ScheduleUpdate, db: DbSession) -> CrawlSchedule:
    schedule = db.get(CrawlSchedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")

    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(schedule, key, value)

    # If the cadence changed, recompute the next run time.
    if any(k in data for k in ("frequency_type", "interval_minutes", "time_of_day")):
        schedule.next_run_at = compute_next_run(
            schedule.frequency_type, schedule.interval_minutes, schedule.time_of_day
        )

    db.commit()
    db.refresh(schedule)
    return schedule


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(schedule_id: UUID, db: DbSession) -> None:
    schedule = db.get(CrawlSchedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    db.delete(schedule)
    db.commit()


@router.post("/{schedule_id}/run-now")
def run_schedule_now(schedule_id: UUID, db: DbSession) -> dict:
    from datetime import UTC, datetime

    schedule = db.get(CrawlSchedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    enqueued = enqueue_schedule_crawls(db, schedule)
    schedule.last_run_at = datetime.now(UTC)
    db.commit()
    return {"enqueued": enqueued}
