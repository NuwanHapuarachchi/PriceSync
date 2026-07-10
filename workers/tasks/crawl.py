"""Crawl worker task — the core scraping pipeline.

Fixes WRK-1: request_log written on every failure path (not just success).
Fixes WRK-2: single transaction (alert eval before commit, no inner commit).
Fixes WRK-9: proper error_type classification instead of everything being "timeout".
Fixes ML-2 (partial): uses deterministic hash for domain/geo encoding.
Integrates OPS-1: passes job_id to update Redis-backed progress counters.
"""

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import redis
import tldextract
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from api.config import settings
from api.database import SessionLocal
from api.models.competitor_url import CompetitorUrl
from api.models.ml_routing_decision import MlRoutingDecision
from api.models.price_event import PriceEvent
from api.models.request_log import RequestLog
from api.models.sku import Sku
from api.services.alert_engine import evaluate_alerts
from api.services.price_normalizer import compute_total_landed, normalize_price
from extractors.registry import build_extractor
from ml.features import deterministic_hash
from normalizer.confidence_scorer import compute_confidence, price_is_implausible
from proxy.ip_check import get_exit_ip
from proxy.session_manager import SessionManager
from scrapers.captcha_signals import detect_captcha
from scrapers.dispatcher import dispatch
from scrapers.tier2 import playwright_scraper as screenshot_scraper
from workers import celery_app

logger = logging.getLogger(__name__)

# Module-level Redis client (hoisted from per-task creation)
_redis_client: redis.Redis | None = None


def _get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.redis_url)
    return _redis_client


def _classify_error(result) -> str | None:
    """WRK-9 fix: properly classify error types instead of everything being 'timeout'."""
    if result.captcha_detected:
        return "captcha"
    if result.error:
        error_lower = result.error.lower()
        if "price extraction missing" in error_lower:
            return "price_missing"
        if "http/2" in error_lower or "protocol" in error_lower or "err_http2" in error_lower:
            return "protocol_error"
        if "timeout" in error_lower:
            return "timeout"
        if "not installed" in error_lower:
            return "dependency_missing"
        if "407" in error_lower or "proxy" in error_lower:
            return "proxy_auth"
        if "connection" in error_lower or "refused" in error_lower:
            return "connection_error"
        if "dns" in error_lower:
            return "dns_error"
        return "unknown"
    if result.http_status and result.http_status >= 400:
        return f"http_{result.http_status}"
    return None


def _recent_price_median(db: Session, sku_id: uuid.UUID, domain: str, limit: int = 5) -> float | None:
    """Recent qty=1 price median for this SKU/domain, used to sanity-check a new
    extraction (e.g. catches a bulk/quantity-break price picked up as the unit
    price — it will be wildly below the domain's own recent history)."""
    rows = db.execute(
        select(PriceEvent.price)
        .where(
            PriceEvent.sku_id == sku_id,
            PriceEvent.domain == domain,
            PriceEvent.price.is_not(None),
        )
        .order_by(PriceEvent.scraped_at.desc())
        .limit(limit)
    ).scalars().all()
    values = sorted(float(v) for v in rows if v is not None)
    if not values:
        return None
    mid = len(values) // 2
    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2


def _build_features(domain: str, geo: str, db: Session) -> dict:
    row = db.execute(
        text(
            """
            SELECT
                AVG(CASE WHEN NOT extraction_success THEN 1.0 ELSE 0.0 END) AS prior_block_rate_7d,
                AVG(CASE WHEN captcha_signal THEN 1.0 ELSE 0.0 END) AS prior_captcha_rate_7d,
                COUNT(*) AS prior_sample_size_7d
            FROM request_logs
            WHERE domain = :domain
              AND created_at > NOW() - INTERVAL '7 days'
            """
        ),
        {"domain": domain},
    ).mappings().first()

    return {
        # ML-2 fix: shared deterministic_hash (same fn as training in ml/features.py)
        "domain_hash": deterministic_hash(domain),
        "page_type": 0,
        "proxy_type": 0,
        "proxy_type_label": "residential_rotating",
        "geo_country_code": deterministic_hash(geo or "US"),
        "session_request_n": 0,
        "session_age_minutes": 0,
        "hour_of_day": datetime.now(UTC).hour,
        "prior_block_rate_7d": float(row["prior_block_rate_7d"] or 0.2) if row else 0.2,
        "prior_captcha_rate_7d": float(row["prior_captcha_rate_7d"] or 0.0) if row else 0.0,
        "prior_sample_size_7d": int(row["prior_sample_size_7d"] or 0) if row else 0,
    }


def _capture_evidence_screenshot(
    url: str,
    domain: str,
    geo: str,
    session_mgr: SessionManager,
) -> str | None:
    """Capture browser evidence for Tier 1 successes, which do not screenshot."""
    try:
        evidence = asyncio.run(
            screenshot_scraper.scrape(
                url,
                domain,
                geo=geo,
                use_sticky=False,
                session_mgr=session_mgr,
            )
        )
        if evidence.success and not evidence.captcha_detected:
            return evidence.screenshot_path
        logger.info(
            "Discarding blocked evidence screenshot for %s (captcha=%s, status=%s, error=%s)",
            url,
            evidence.captcha_detected,
            evidence.http_status,
            evidence.error,
        )
        return None
    except Exception:
        logger.warning("Evidence screenshot capture failed for %s", url, exc_info=True)
        return None


def _mark_blocked_html(result) -> None:
    """Prevent challenge pages with structured data from being saved as prices."""
    if not result.raw_html:
        return
    if detect_captcha(result.raw_html, http_status=result.http_status):
        result.success = False
        result.captcha_detected = True
        result.error = result.error or "captcha detected in response body"


def _process_crawl(sku_id: str, competitor_url_id: str, geo: str, job_id: str | None = None) -> dict:
    db = SessionLocal()
    redis_client = _get_redis()
    session_mgr = SessionManager(redis_client)

    try:
        curl = db.get(CompetitorUrl, uuid.UUID(competitor_url_id))
        if not curl:
            return {"status": "error", "detail": "competitor_url not found"}

        domain = tldextract.extract(curl.url).registered_domain
        features = _build_features(domain, geo, db)
        extractor = build_extractor(domain)
        result, decision = asyncio.run(
            dispatch(curl.url, geo, session_mgr, features, extractor=extractor)
        )
        _mark_blocked_html(result)

        # Best-effort: record the proxy exit IP for this attempt (per-attempt stats).
        if settings.capture_exit_ip and result.proxy_url:
            try:
                result.exit_ip = asyncio.run(get_exit_ip(result.proxy_url))
            except Exception:
                logger.debug("Exit IP capture failed for %s", curl.url, exc_info=True)

        # WRK-1 fix: build request_log early — it will be saved on success AND failure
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
            error_type=_classify_error(result),  # WRK-9: proper classification
            tier_used=result.tier_used,
            exit_ip=result.exit_ip,
        )

        extracted = {}
        if result.success and result.raw_html:
            try:
                extracted = extractor(result.raw_html)
                price = extracted.get("price")
                stock = extracted.get("stock_status")
                history_median = (
                    _recent_price_median(db, uuid.UUID(sku_id), domain) if price is not None else None
                )
                result.confidence = compute_confidence(result, price, stock, history_median=history_median)
                if price is not None:
                    # Hard sanity guard: reject grossly-wrong extractions outright
                    # (e.g. a $3.98 accessory scraped for a $150 product) rather
                    # than saving them at reduced confidence. Anchor on the SKU's
                    # own our_price when known, else its recent price median.
                    sku = db.get(Sku, uuid.UUID(sku_id))
                    anchor = (
                        float(sku.our_price)
                        if sku and sku.our_price is not None
                        else history_median
                    )
                    if price_is_implausible(price, anchor):
                        logger.warning(
                            "Rejecting implausible price %s for %s (%s) — anchor=%s",
                            price, domain, curl.url, anchor,
                        )
                        request_log.error_type = "implausible_price"
                    else:
                        result.success = True
                        result.price = price
                        result.quantity = extracted.get("quantity") or 1
                        result.price_breaks = extracted.get("price_breaks")
                        result.currency = extracted.get("currency")
                        result.stock_status = stock
                        result.shipping_cost = extracted.get("shipping_cost")
                        request_log.extraction_success = True
                        request_log.error_type = None  # Clear error on success
            except Exception as exc:
                # WRK-1: extraction error still gets logged
                logger.exception("Extraction failed for %s: %s", curl.url, exc)
                request_log.error_type = "extraction_error"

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
            if not result.screenshot_path and result.tier_used == 1:
                result.screenshot_path = _capture_evidence_screenshot(
                    curl.url,
                    domain,
                    geo,
                    session_mgr,
                )

            price_usd = normalize_price(result.price, result.currency)
            shipping = result.shipping_cost or 0
            event = PriceEvent(
                sku_id=uuid.UUID(sku_id),
                competitor_url_id=curl.id,
                domain=domain,
                url=curl.url,
                price=Decimal(str(result.price)),
                quantity=Decimal(str(result.quantity or 1)),
                price_breaks=result.price_breaks,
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

            # WRK-2 fix: evaluate alerts BEFORE commit (single transaction)
            evaluate_alerts(db, event.id)

        # Single commit for everything (WRK-2)
        db.commit()

        # OPS-1: update job progress in Redis
        if job_id:
            try:
                from api.routers.jobs import update_job_progress
                update_job_progress(job_id)
            except Exception:
                logger.warning("Failed to update job progress for %s", job_id, exc_info=True)

        return {
            "status": "ok" if request_log.extraction_success else "failed",
            "price_event_id": price_event_id,
            "tier_used": result.tier_used,
            "block_risk": decision["block_risk"],
        }
    except Exception as exc:
        # WRK-1 fix: log failure and attempt to write a minimal request_log
        logger.exception("Crawl task failed for sku=%s, url=%s: %s", sku_id, competitor_url_id, exc)
        try:
            db.rollback()
            error_log = RequestLog(
                sku_id=uuid.UUID(sku_id),
                competitor_url_id=uuid.UUID(competitor_url_id),
                domain="unknown",
                extraction_success=False,
                error_type="task_error",
                tier_used=0,
            )
            db.add(error_log)
            db.commit()
        except Exception:
            logger.warning("Failed to write error request_log", exc_info=True)
        raise
    finally:
        db.close()


@celery_app.task(
    name="workers.tasks.crawl.crawl_sku_competitor",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    acks_late=True,  # WRK-8: don't lose tasks on OOM-kill
)
def crawl_sku_competitor(
    self, sku_id: str, competitor_url_id: str, geo: str = "US", job_id: str | None = None
) -> dict:
    from celery.exceptions import SoftTimeLimitExceeded

    def _bump_progress() -> None:
        if job_id:
            try:
                from api.routers.jobs import update_job_progress
                update_job_progress(job_id)
            except Exception:
                pass

    try:
        return _process_crawl(sku_id, competitor_url_id, geo, job_id)
    except SoftTimeLimitExceeded:
        # WRK-10: a hung scrape hit the soft time limit. Don't retry — a task that
        # hangs once (e.g. bestbuy's redirect loop) will hang again, and retrying
        # 3x would re-wedge a worker slot for another ~15 min. Fail cleanly and
        # let the job finish.
        logger.warning(
            "crawl_sku_competitor timed out (soft limit) for competitor_url=%s — not retrying",
            competitor_url_id,
        )
        _bump_progress()
        return {"status": "error", "detail": "soft_time_limit_exceeded"}
    except Exception as exc:
        # OPS-1: update job progress even on failure
        _bump_progress()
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
