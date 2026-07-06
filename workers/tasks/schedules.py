"""Celery beat task: fire due crawl schedules.

Runs every minute, finds enabled schedules whose next_run_at has passed, enqueues
their crawls, and reschedules them. Simple DB-driven scheduling — no dynamic beat
reconfiguration needed.
"""

import logging
from datetime import UTC, datetime

from sqlalchemy import select

from api.database import SessionLocal
from api.models.crawl_schedule import CrawlSchedule
from api.services.schedule_service import compute_next_run, enqueue_schedule_crawls
from workers import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="workers.tasks.schedules.process_due_schedules")
def process_due_schedules() -> dict:
    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        due = db.scalars(
            select(CrawlSchedule).where(
                CrawlSchedule.enabled.is_(True),
                CrawlSchedule.next_run_at.is_not(None),
                CrawlSchedule.next_run_at <= now,
            )
        ).all()

        enqueued_total = 0
        for schedule in due:
            try:
                n = enqueue_schedule_crawls(db, schedule)
                schedule.last_run_at = now
                schedule.next_run_at = compute_next_run(
                    schedule.frequency_type,
                    schedule.interval_minutes,
                    schedule.time_of_day,
                    now,
                )
                enqueued_total += n
                logger.info("Schedule '%s' fired %d crawl(s)", schedule.name, n)
            except Exception:
                logger.exception("Failed to run schedule %s", schedule.id)

        db.commit()
        return {"schedules_due": len(due), "crawls_enqueued": enqueued_total}
    finally:
        db.close()
