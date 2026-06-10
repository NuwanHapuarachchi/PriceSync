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

beat_schedule = {
    "nightly-ml-retrain": {
        "task": "workers.tasks.ml_retrain.retrain_proxy_model",
        "schedule": crontab(hour=2, minute=0),
    },
    "sku-price-check-every-4h": {
        "task": "workers.tasks.crawl.enqueue_all_due_checks",
        "schedule": crontab(minute=0, hour="*/4"),
    },
}
