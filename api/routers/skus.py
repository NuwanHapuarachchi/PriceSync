"""SKUs router.

Fixes CORR-1: adds our_price to create/update.
Fixes F-11: exposes price_event_id in CompetitorPriceSummary.
"""

from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased, selectinload

from api.dependencies import DbSession
from api.models.competitor_url import CompetitorUrl
from api.models.ml_routing_decision import MlRoutingDecision
from api.models.price_event import PriceEvent
from api.models.request_log import RequestLog
from api.models.sku import Sku
from api.schemas.sku import (
    CompetitorPriceSummary,
    CompetitorUrlCreate,
    CompetitorUrlRead,
    CompetitorUrlUpdate,
    SkuCreate,
    SkuRead,
    SkuUpdate,
    SkuWithPrices,
)

router = APIRouter(prefix="/skus", tags=["skus"])


@router.post("", response_model=SkuRead, status_code=status.HTTP_201_CREATED)
def create_sku(payload: SkuCreate, db: DbSession) -> Sku:
    sku = Sku(
        internal_sku=payload.internal_sku,
        product_name=payload.product_name,
        our_price=payload.our_price,  # CORR-1
        target_geos=payload.target_geos,
    )
    db.add(sku)
    db.flush()

    for url_data in payload.competitor_urls:
        db.add(
            CompetitorUrl(
                sku_id=sku.id,
                domain=url_data.domain,
                url=url_data.url,
                geo=url_data.geo,
            )
        )

    db.commit()
    db.refresh(sku)
    return db.scalar(select(Sku).options(selectinload(Sku.competitor_urls)).where(Sku.id == sku.id))


@router.patch("/{sku_id}", response_model=SkuRead)
def update_sku(sku_id: UUID, payload: SkuUpdate, db: DbSession) -> Sku:
    """Update a SKU (partial update). CORR-1: allows setting our_price."""
    sku = db.get(Sku, sku_id)
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(sku, key, value)

    try:
        db.commit()
    except IntegrityError:
        # internal_sku has a unique constraint — surface a clean 409 instead of a 500
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another SKU already uses that product ID (internal_sku).",
        )
    db.refresh(sku)
    return db.scalar(select(Sku).options(selectinload(Sku.competitor_urls)).where(Sku.id == sku.id))


@router.get("", response_model=list[SkuWithPrices])
def list_skus(db: DbSession) -> list[SkuWithPrices]:
    skus = db.scalars(
        select(Sku).options(selectinload(Sku.competitor_urls)).order_by(Sku.created_at.desc())
    ).all()
    competitor_url_ids = [curl.id for sku in skus for curl in sku.competitor_urls]

    latest_by_competitor: dict[UUID, PriceEvent] = {}
    if competitor_url_ids:
        ranked_events = (
            select(
                PriceEvent,
                func.row_number()
                .over(
                    partition_by=PriceEvent.competitor_url_id,
                    order_by=PriceEvent.scraped_at.desc(),
                )
                .label("row_n"),
            )
            .where(PriceEvent.competitor_url_id.in_(competitor_url_ids))
            .subquery()
        )
        latest_event = aliased(PriceEvent, ranked_events)
        latest_rows = db.scalars(select(latest_event).where(ranked_events.c.row_n == 1)).all()
        latest_by_competitor = {
            event.competitor_url_id: event
            for event in latest_rows
            if event.competitor_url_id is not None
        }

    results: list[SkuWithPrices] = []

    for sku in skus:
        competitors: list[CompetitorPriceSummary] = []
        for curl in sku.competitor_urls:
            if not curl.active:
                continue  # hide removed (soft-deleted) competitor URLs
            latest = latest_by_competitor.get(curl.id)
            if latest:
                competitors.append(
                    CompetitorPriceSummary(
                        domain=latest.domain,
                        url=latest.url,
                        price=latest.price,
                        currency=latest.currency,
                        stock_status=latest.stock_status,
                        shipping_cost=latest.shipping_cost,
                        total_landed=latest.total_landed,
                        geo=latest.geo,
                        confidence=latest.confidence,
                        price_event_id=str(latest.id),  # F-11: expose for evidence tab
                        scraped_at=latest.scraped_at,
                        tier_used=latest.tier_used,
                        proxy_type=latest.proxy_type,
                    )
                )
            else:
                competitors.append(
                    CompetitorPriceSummary(domain=curl.domain, url=curl.url, geo=curl.geo)
                )

        results.append(
            SkuWithPrices(
                sku_id=sku.id,
                internal_sku=sku.internal_sku,
                product_name=sku.product_name,
                our_price=float(sku.our_price) if sku.our_price is not None else None,  # CORR-1
                target_geos=sku.target_geos,
                competitors=competitors,
            )
        )
    return results


@router.delete("/{sku_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sku(sku_id: UUID, db: DbSession) -> None:
    sku = db.get(Sku, sku_id)
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")

    # request_logs (and their ml_routing_decisions) reference the SKU and its
    # competitor URLs but have NO ON DELETE CASCADE and are NOT part of the SKU's
    # ORM cascade. Once a SKU has been crawled, these rows exist, so deleting the
    # SKU directly would raise a foreign-key violation. Remove them bottom-up first.
    curl_ids = db.scalars(
        select(CompetitorUrl.id).where(CompetitorUrl.sku_id == sku_id)
    ).all()
    rl_filter = RequestLog.sku_id == sku_id
    if curl_ids:
        rl_filter = or_(rl_filter, RequestLog.competitor_url_id.in_(curl_ids))
    rl_ids = db.scalars(select(RequestLog.id).where(rl_filter)).all()
    if rl_ids:
        db.execute(
            delete(MlRoutingDecision).where(MlRoutingDecision.request_log_id.in_(rl_ids))
        )
        db.execute(delete(RequestLog).where(RequestLog.id.in_(rl_ids)))

    # price_events, alerts and competitor_urls are removed via the SKU's ORM
    # cascade (cascade="all, delete-orphan" on the Sku relationships).
    db.delete(sku)
    db.commit()


@router.post("/{sku_id}/urls", response_model=CompetitorUrlRead, status_code=status.HTTP_201_CREATED)
def add_competitor_url(sku_id: UUID, payload: CompetitorUrlCreate, db: DbSession) -> CompetitorUrl:
    sku = db.get(Sku, sku_id)
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")

    curl = CompetitorUrl(
        sku_id=sku_id,
        domain=payload.domain,
        url=payload.url,
        geo=payload.geo,
    )
    db.add(curl)
    db.commit()
    db.refresh(curl)
    return curl


@router.get("/{sku_id}/urls", response_model=list[CompetitorUrlRead])
def list_competitor_urls(sku_id: UUID, db: DbSession) -> list[CompetitorUrl]:
    sku = db.get(Sku, sku_id)
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")
    return list(
        db.scalars(
            select(CompetitorUrl)
            .where(CompetitorUrl.sku_id == sku_id, CompetitorUrl.active.is_(True))
        )
    )


@router.patch("/{sku_id}/urls/{url_id}", response_model=CompetitorUrlRead)
def update_competitor_url(
    sku_id: UUID, url_id: UUID, payload: CompetitorUrlUpdate, db: DbSession
) -> CompetitorUrl:
    """Edit a competitor URL's address, geo, or active flag."""
    curl = db.get(CompetitorUrl, url_id)
    if not curl or curl.sku_id != sku_id:
        raise HTTPException(status_code=404, detail="Competitor URL not found")

    update_data = payload.model_dump(exclude_unset=True)
    if "url" in update_data and update_data["url"]:
        # Keep the stored domain consistent with the new URL
        hostname = urlparse(update_data["url"]).hostname or ""
        curl.domain = hostname.replace("www.", "", 1) if hostname else curl.domain
    for key, value in update_data.items():
        setattr(curl, key, value)

    db.commit()
    db.refresh(curl)
    return curl


@router.delete("/{sku_id}/urls/{url_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_competitor_url(sku_id: UUID, url_id: UUID, db: DbSession) -> None:
    """Remove a competitor URL from tracking.

    Soft-delete (active=False) rather than a hard row delete: price_events and
    request_logs reference this URL without ON DELETE CASCADE, so a hard delete
    would either raise a FK violation or destroy price history. Deactivating
    stops future crawls and hides it from the dashboard while preserving history.
    """
    curl = db.get(CompetitorUrl, url_id)
    if not curl or curl.sku_id != sku_id:
        raise HTTPException(status_code=404, detail="Competitor URL not found")
    curl.active = False
    db.commit()
