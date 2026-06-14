import uuid

from api.database import SessionLocal
from api.services.alert_engine import evaluate_alerts
from workers import celery_app


@celery_app.task(name="workers.tasks.alerts.evaluate_alerts_task")
def evaluate_alerts_task(price_event_id: str) -> dict:
    db = SessionLocal()
    try:
        alerts = evaluate_alerts(db, uuid.UUID(price_event_id))
        return {"created": len(alerts)}
    finally:
        db.close()
