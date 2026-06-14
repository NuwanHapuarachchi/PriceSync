from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from api.dependencies import DbSession
from api.models.alert import Alert
from api.schemas.alert import AlertDismiss, AlertRead
from api.services.alert_engine import get_active_alerts

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertRead])
def list_alerts(
    db: DbSession,
    include_dismissed: bool = Query(False),
) -> list[Alert]:
    return get_active_alerts(db, include_dismissed=include_dismissed)


@router.patch("/{alert_id}", response_model=AlertRead)
def dismiss_alert(alert_id: UUID, payload: AlertDismiss, db: DbSession) -> Alert:
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.dismissed = payload.dismissed
    db.commit()
    db.refresh(alert)
    return alert
