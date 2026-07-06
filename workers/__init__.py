from celery import Celery

from api.config import settings

celery_app = Celery(
    "pricesync",
    include=[
        "workers.tasks.crawl",
        "workers.tasks.alerts",
        "workers.tasks.ml_retrain",
        "workers.tasks.proxy_credentials",
        "workers.tasks.schedules",
    ],
)
celery_app.config_from_object("workers.celeryconfig")

# Ensure Redis URL is set at runtime
celery_app.conf.broker_url = settings.redis_url
celery_app.conf.result_backend = settings.redis_url
