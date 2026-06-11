"""Alert engine — evaluates price events and creates alerts.

Fixes CORR-1: real undercut detection using sku.our_price.
Fixes CORR-2: stockout alert dedup (skip if non-dismissed alert exists for same sku+domain).
Fixes SEC-3: prev-event ordering guard (scraped_at <= event.scraped_at).
Fixes WRK-2 (partial): no inner commit — caller controls the transaction.
"""

import logging
from decimal import Decimal

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from api.models.alert import Alert
from api.models.price_event import PriceEvent
from api.models.sku import Sku

logger = logging.getLogger(__name__)

# Configurable threshold (would come from settings in production)
PRICE_DROP_THRESHOLD_PCT = Decimal("5")


def evaluate_alerts(db: Session, price_event_id) -> list[Alert]:
    event = db.get(PriceEvent, price_event_id)
    if not event or event.price_usd is None:
        return []

    created: list[Alert] = []
    sku = db.get(Sku, event.sku_id)
    if not sku:
        return []

    # SEC-3 fix: only look at events scraped BEFORE this one
    prev_event = db.scalar(
        select(PriceEvent)
        .where(
            PriceEvent.competitor_url_id == event.competitor_url_id,
            PriceEvent.id != event.id,
            PriceEvent.price_usd.isnot(None),
            PriceEvent.scraped_at <= event.scraped_at,  # SEC-3: ordering guard
        )
        .order_by(PriceEvent.scraped_at.desc())
        .limit(1)
    )

    # CORR-1: Real undercut detection — competitor price below our price
    if sku.our_price is not None and event.price_usd < sku.our_price:
        diff_pct = ((sku.our_price - event.price_usd) / sku.our_price * 100)
        alert = Alert(
            sku_id=event.sku_id,
            alert_type="undercut",
            domain=event.domain,
            our_price=sku.our_price,
            competitor_price=event.price_usd,
            diff_pct=diff_pct.quantize(Decimal("0.01")),
        )
        db.add(alert)
        created.append(alert)

    # Price drop: competitor price dropped significantly vs. their own last known price
    if prev_event and prev_event.price_usd and event.price_usd < prev_event.price_usd:
        diff_pct = ((prev_event.price_usd - event.price_usd) / prev_event.price_usd * 100)
        if diff_pct >= PRICE_DROP_THRESHOLD_PCT:
            alert = Alert(
                sku_id=event.sku_id,
                alert_type="price_drop",
                domain=event.domain,
                our_price=prev_event.price_usd,  # prev_price (rename in the future)
                competitor_price=event.price_usd,
                diff_pct=diff_pct.quantize(Decimal("0.01")),
            )
            db.add(alert)
            created.append(alert)

    # CORR-2: Stockout opportunity with dedup — skip if non-dismissed alert already exists
    if event.stock_status == "out_of_stock":
        existing_stockout = db.scalar(
            select(Alert).where(
                and_(
                    Alert.sku_id == event.sku_id,
                    Alert.domain == event.domain,
                    Alert.alert_type == "stockout_opportunity",
                    Alert.dismissed.is_(False),
                )
            )
        )
        if not existing_stockout:
            alert = Alert(
                sku_id=event.sku_id,
                alert_type="stockout_opportunity",
                domain=event.domain,
                competitor_price=event.price_usd,
            )
            db.add(alert)
            created.append(alert)

    # WRK-2 fix: no inner commit — caller controls the transaction
    return created


def get_active_alerts(db: Session, limit: int = 100, include_dismissed: bool = False) -> list[Alert]:
    stmt = select(Alert).order_by(Alert.created_at.desc()).limit(limit)
    if not include_dismissed:
        stmt = stmt.where(Alert.dismissed.is_(False))
    return list(db.scalars(stmt))
