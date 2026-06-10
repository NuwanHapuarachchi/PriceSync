from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models.alert import Alert
from api.models.price_event import PriceEvent
from api.models.sku import Sku


def evaluate_alerts(db: Session, price_event_id) -> list[Alert]:
    event = db.get(PriceEvent, price_event_id)
    if not event or event.price_usd is None:
        return []

    created: list[Alert] = []
    sku = db.get(Sku, event.sku_id)
    if not sku:
        return []

    # Undercut: competitor materially cheaper than a reference (MVP: flag if < $50 placeholder)
    if event.stock_status == "in_stock" and event.price_usd < Decimal("50"):
        alert = Alert(
            sku_id=event.sku_id,
            alert_type="undercut",
            domain=event.domain,
            our_price=None,
            competitor_price=event.price_usd,
            diff_pct=None,
        )
        db.add(alert)
        created.append(alert)

    # Stockout opportunity: competitor out of stock
    if event.stock_status == "out_of_stock":
        alert = Alert(
            sku_id=event.sku_id,
            alert_type="stockout_opportunity",
            domain=event.domain,
            competitor_price=event.price_usd,
        )
        db.add(alert)
        created.append(alert)

    if created:
        db.commit()
    return created


def get_active_alerts(db: Session, limit: int = 100) -> list[Alert]:
    stmt = (
        select(Alert)
        .where(Alert.dismissed.is_(False))
        .order_by(Alert.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))
