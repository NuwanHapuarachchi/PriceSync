"""Crawl-schedule helpers: compute the next run time and enqueue a schedule's crawls.

Shared by the API router (create/run-now) and the beat task (process due schedules).
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.competitor_url import CompetitorUrl
from api.models.crawl_schedule import CrawlSchedule

DEFAULT_INTERVAL_MINUTES = 360  # 6h
DEFAULT_DAILY_TIME = "09:00"


def compute_next_run(
    frequency_type: str,
    interval_minutes: int | None,
    time_of_day: str | None,
    from_dt: datetime | None = None,
) -> datetime:
    """Next fire time after `from_dt` (UTC)."""
    base = from_dt or datetime.now(UTC)

    if frequency_type == "daily":
        try:
            hh, mm = (time_of_day or DEFAULT_DAILY_TIME).split(":")
            hour, minute = int(hh), int(mm)
        except (ValueError, AttributeError):
            hour, minute = 9, 0
        nxt = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if nxt <= base:
            nxt += timedelta(days=1)
        return nxt

    # interval
    minutes = interval_minutes if interval_minutes and interval_minutes > 0 else DEFAULT_INTERVAL_MINUTES
    return base + timedelta(minutes=minutes)


def enqueue_schedule_crawls(db: Session, schedule: CrawlSchedule) -> int:
    """Enqueue a crawl task for every active competitor URL in the schedule's scope.

    Returns the number of crawls enqueued.
    """
    # Lazy import so the API process doesn't pull the worker task graph at startup.
    from workers.tasks.crawl import crawl_sku_competitor

    stmt = select(CompetitorUrl.sku_id, CompetitorUrl.id, CompetitorUrl.geo).where(
        CompetitorUrl.active.is_(True)
    )
    if schedule.sku_id is not None:
        stmt = stmt.where(CompetitorUrl.sku_id == schedule.sku_id)

    count = 0
    for sku_id, competitor_url_id, url_geo in db.execute(stmt).all():
        crawl_sku_competitor.delay(
            str(sku_id), str(competitor_url_id), schedule.geo or url_geo or "US"
        )
        count += 1
    return count
