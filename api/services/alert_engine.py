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

    # Find the previous price event for the same competitor URL
    prev_event = db.scalar(
        select(PriceEvent)
        .where(
            PriceEvent.competitor_url_id == event.competitor_url_id,
            PriceEvent.id != event.id,
            PriceEvent.price_usd.isnot(None),
        )
        .order_by(PriceEvent.scraped_at.desc())
        .limit(1)
    )

    # Undercut / price drop: competitor price dropped significantly vs. last known price
    if prev_event and prev_event.price_usd and event.price_usd < prev_event.price_usd:
        diff_pct = ((prev_event.price_usd - event.price_usd) / prev_event.price_usd * 100)
        if diff_pct >= Decimal("5"):
            alert = Alert(
                sku_id=event.sku_id,
                alert_type="price_drop",
                domain=event.domain,
                our_price=prev_event.price_usd,
                competitor_price=event.price_usd,
                diff_pct=diff_pct.quantize(Decimal("0.01")),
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

