from ml.trainer import run_nightly_retrain
from workers import celery_app


@celery_app.task(name="workers.tasks.ml_retrain.retrain_proxy_model")
def retrain_proxy_model() -> dict:
    metrics = run_nightly_retrain()
    return metrics or {"skipped": True, "reason": "insufficient data"}
