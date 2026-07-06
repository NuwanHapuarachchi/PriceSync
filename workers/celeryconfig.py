"""Celery configuration.

Fixes WRK-7: task_ignore_result + result_expires.
Fixes WRK-8: acks_late for crash safety.
"""

from celery.schedules import crontab

from api.config import settings

broker_url = settings.redis_url
result_backend = settings.redis_url
task_serializer = "json"
accept_content = ["json"]
result_serializer = "json"
timezone = "UTC"
enable_utc = True
worker_prefetch_multiplier = 1
beat_scheduler = "redbeat.RedBeatScheduler"
redbeat_redis_url = settings.redis_url

# WRK-7: don't store results unless explicitly needed — saves Redis memory
task_ignore_result = True
result_expires = 3600  # 1 hour expiry for any results that are stored

# WRK-8: acknowledge tasks after completion, not before — prevents task loss on OOM-kill
task_acks_late = True

# WRK-10: bound every task's wall-clock time. Without this a hung browser call
# (e.g. bestbuy's JS-redirect loop stalling past the per-goto timeout) wedges its
# worker slot forever — at --concurrency=2 a single hang halves throughput and a
# second freezes the worker. A full dispatch escalates through T2 residential ->
# T2 ISP -> T3 camoufox with warm-ups (~2-3 min worst case), so the soft limit is
# set generously above that. The soft limit raises SoftTimeLimitExceeded (caught,
# logged, retried cleanly); the hard limit force-kills the worker child as a
# backstop if the soft signal can't be delivered (e.g. blocked in a C call).
task_soft_time_limit = 300  # 5 min — clean, catchable timeout
task_time_limit = 360       # 6 min — hard kill backstop

beat_schedule = {
    "nightly-ml-retrain": {
        "task": "workers.tasks.ml_retrain.retrain_proxy_model",
        "schedule": crontab(hour=2, minute=0),
    },
    "sku-price-check-every-4h": {
        "task": "workers.tasks.crawl.enqueue_all_due_checks",
        "schedule": crontab(minute=0, hour="*/4"),
    },
    # Provision/renew Torch proxy sub-users ahead of expiry (no-op if auto-provision off).
    "refresh-proxy-credentials-every-15m": {
        "task": "workers.tasks.proxy_credentials.refresh_proxy_credentials",
        "schedule": crontab(minute="*/15"),
    },
    # Fire any user-defined crawl schedules that are due (checks every minute).
    "process-crawl-schedules-every-minute": {
        "task": "workers.tasks.schedules.process_due_schedules",
        "schedule": crontab(minute="*"),
    },
}
