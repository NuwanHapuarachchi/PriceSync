"""Tests for Redis-backed crawl job initialization."""

import uuid
from unittest.mock import MagicMock

from api.routers import jobs
from api.schemas.job import JobTriggerRequest
from workers.tasks.crawl import crawl_sku_competitor


class _RecordingRedis:
    def __init__(self, events):
        self.events = events

    def hset(self, *args, **kwargs):
        self.events.append(("hset", args, kwargs))

    def expire(self, *args):
        self.events.append(("expire", args))

    def lpush(self, *args):
        self.events.append(("lpush", args))

    def ltrim(self, *args):
        self.events.append(("ltrim", args))


def _db_with_pairs(pairs):
    db = MagicMock()
    db.execute.return_value.all.return_value = pairs
    return db


def test_job_record_exists_before_tasks_are_published(monkeypatch):
    events = []
    redis_client = _RecordingRedis(events)
    monkeypatch.setattr(jobs, "_get_redis", lambda: redis_client)
    monkeypatch.setattr(
        crawl_sku_competitor,
        "delay",
        lambda *args: events.append(("delay", args)),
    )
    pair = (uuid.uuid4(), uuid.uuid4(), "US")

    result = jobs.trigger_jobs(
        JobTriggerRequest(all_active=True),
        _db_with_pairs([pair]),
    )

    assert result.status == "enqueued"
    assert result.tasks_enqueued == 1
    assert next(i for i, event in enumerate(events) if event[0] == "hset") < next(
        i for i, event in enumerate(events) if event[0] == "delay"
    )


def test_empty_job_is_completed_immediately(monkeypatch):
    events = []
    monkeypatch.setattr(jobs, "_get_redis", lambda: _RecordingRedis(events))
    delay = MagicMock()
    monkeypatch.setattr(crawl_sku_competitor, "delay", delay)

    result = jobs.trigger_jobs(
        JobTriggerRequest(all_active=True),
        _db_with_pairs([]),
    )

    assert result.status == "completed"
    assert result.tasks_enqueued == 0
    delay.assert_not_called()
