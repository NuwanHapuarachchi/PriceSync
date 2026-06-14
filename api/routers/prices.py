from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from api.dependencies import DbSession, pagination
from api.models.price_event import PriceEvent
from api.models.sku import Sku
from api.schemas.price import PriceEventRead
from api.schemas.sku import CompetitorPriceSummary, SkuWithPrices

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("/{sku_id}/history", response_model=list[PriceEventRead])
def price_history(sku_id: UUID, db: DbSession, page_info: dict = Depends(pagination)) -> list[PriceEvent]:
    sku = db.get(Sku, sku_id)
    if not sku:
        raise HTTPException(status_code=404, detail="SKU not found")

    stmt = (
        select(PriceEvent)
        .where(PriceEvent.sku_id == sku_id)
        .order_by(PriceEvent.scraped_at.desc())
        .offset(page_info["offset"])
        .limit(page_info["page_size"])
    )
    return list(db.scalars(stmt))


@router.get("/latest", response_model=list[SkuWithPrices])
def latest_prices(db: DbSession) -> list[SkuWithPrices]:
    from api.routers.skus import list_skus

    return list_skus(db)
