import asyncio
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import redis
import tldextract
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from api.config import settings
from api.models.competitor_url import CompetitorUrl
from api.models.ml_routing_decision import MlRoutingDecision
from api.models.price_event import PriceEvent
from api.models.request_log import RequestLog
from api.services.alert_engine import evaluate_alerts
from api.services.price_normalizer import compute_total_landed, normalize_price
from extractors.registry import get_extractor
from normalizer.confidence_scorer import compute_confidence
from proxy.session_manager import SessionManager
from scrapers.dispatcher import dispatch
from workers import celery_app

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


def _build_features(domain: str, geo: str, db: Session) -> dict:
    row = db.execute(
        text(
            """
            SELECT
                AVG(CASE WHEN NOT extraction_success THEN 1.0 ELSE 0.0 END) AS prior_block_rate_7d,
                AVG(CASE WHEN captcha_signal THEN 1.0 ELSE 0.0 END) AS prior_captcha_rate_7d
            FROM request_logs
            WHERE domain = :domain
              AND created_at > NOW() - INTERVAL '7 days'
            """
        ),
        {"domain": domain},
    ).mappings().first()

    return {
        "domain_hash": abs(hash(domain)) % (10**9),
        "page_type": 0,
        "proxy_type": 0,
        "proxy_type_label": "residential_rotating",
        "geo_country_code": abs(hash(geo)) % (10**6),
        "session_request_n": 0,
        "session_age_minutes": 0,
        "hour_of_day": datetime.now(UTC).hour,
        "prior_block_rate_7d": float(row["prior_block_rate_7d"] or 0.2) if row else 0.2,
        "prior_captcha_rate_7d": float(row["prior_captcha_rate_7d"] or 0.0) if row else 0.0,
        "load_time_ms": 0,
        "response_size_bytes": 0,
        "http_status": 200,
        "captcha_signal": 0,
    }


def _process_crawl(sku_id: str, competitor_url_id: str, geo: str) -> dict:
    db = SessionLocal()
    redis_client = redis.from_url(settings.redis_url)
    session_mgr = SessionManager(redis_client)

    try:
        curl = db.get(CompetitorUrl, uuid.UUID(competitor_url_id))
        if not curl:
            return {"status": "error", "detail": "competitor_url not found"}

        domain = tldextract.extract(curl.url).registered_domain
        features = _build_features(domain, geo, db)
        result, decision = asyncio.run(dispatch(curl.url, geo, session_mgr, features))

        request_log = RequestLog(
            sku_id=uuid.UUID(sku_id),
            competitor_url_id=curl.id,
            domain=domain,
            page_type=0,
            proxy_type=result.proxy_type,
            geo_country_code=geo,
            session_id=result.session_id,
            http_status=result.http_status,
            captcha_signal=result.captcha_detected,
            load_time_ms=result.load_time_ms,
            response_size_bytes=result.response_size_bytes,
            extraction_success=False,
            error_type="captcha" if result.captcha_detected else ("timeout" if result.error else None),
            tier_used=result.tier_used,
        )

        extracted = {}
        if result.raw_html:
            extracted = get_extractor(domain)(result.raw_html)
            price = extracted.get("price")
            stock = extracted.get("stock_status")
            result.confidence = compute_confidence(result, price, stock)
            if price is not None:
                result.success = True
                result.price = price
                result.currency = extracted.get("currency")
                result.stock_status = stock
                result.shipping_cost = extracted.get("shipping_cost")
                request_log.extraction_success = True

        db.add(request_log)
        db.flush()

        db.add(
            MlRoutingDecision(
                request_log_id=request_log.id,
                block_risk=Decimal(str(decision["block_risk"])),
                action=decision["action"],
                proxy_type=decision.get("proxy_type"),
                model_version="mvp-0.1",
            )
        )

        price_event_id = None
        if request_log.extraction_success and result.price is not None:
            price_usd = normalize_price(result.price, result.currency)
            shipping = result.shipping_cost or 0
            event = PriceEvent(
                sku_id=uuid.UUID(sku_id),
                competitor_url_id=curl.id,
                domain=domain,
                url=curl.url,
                price=Decimal(str(result.price)),
                currency=result.currency,
                price_usd=price_usd,
                stock_status=result.stock_status,
                shipping_cost=Decimal(str(shipping)) if shipping is not None else None,
                total_landed=compute_total_landed(price_usd, shipping),
                geo=geo,
                confidence=Decimal(str(result.confidence)),
                screenshot_s3=result.screenshot_path,
                tier_used=result.tier_used,
                proxy_type=result.proxy_type,
            )
            db.add(event)
            db.flush()
            price_event_id = str(event.id)

        db.commit()

        if price_event_id:
            evaluate_alerts(db, uuid.UUID(price_event_id))

        return {
            "status": "ok" if request_log.extraction_success else "failed",
            "price_event_id": price_event_id,
            "tier_used": result.tier_used,
            "block_risk": decision["block_risk"],
        }
    finally:
        db.close()


@celery_app.task(
    name="workers.tasks.crawl.crawl_sku_competitor",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def crawl_sku_competitor(self, sku_id: str, competitor_url_id: str, geo: str = "US") -> dict:
    try:
        return _process_crawl(sku_id, competitor_url_id, geo)
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(name="workers.tasks.crawl.enqueue_all_due_checks")
def enqueue_all_due_checks() -> dict:
    db = SessionLocal()
    try:
        pairs = db.execute(
            select(CompetitorUrl.sku_id, CompetitorUrl.id, CompetitorUrl.geo).where(
                CompetitorUrl.active.is_(True)
            )
        ).all()
        count = 0
        for sku_id, competitor_url_id, geo in pairs:
            crawl_sku_competitor.delay(str(sku_id), str(competitor_url_id), geo or "US")
            count += 1
        return {"enqueued": count}
    finally:
        db.close()
