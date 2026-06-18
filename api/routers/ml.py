"""ML insights router.

Fixes BUG-4: uses `is not None` instead of truthiness check for Decimal("0").
"""

from fastapi import APIRouter, Query
from sqlalchemy import text

from api.dependencies import DbSession

router = APIRouter(prefix="/ml", tags=["ml"])


@router.get("/risk-scores")
def risk_scores(db: DbSession) -> list[dict]:
    rows = db.execute(
        text(
            """
            SELECT domain,
                   AVG(CASE WHEN extraction_success THEN 0.0 ELSE 1.0 END) AS block_rate,
                   COUNT(*) AS sample_size
            FROM request_logs
            WHERE created_at > NOW() - INTERVAL '7 days'
            GROUP BY domain
            ORDER BY block_rate DESC
            LIMIT 50
            """
        )
    ).mappings()
    # Cast SQL Decimal/AVG to plain float/int — otherwise it serializes as a JSON
    # string and the dashboard's `sum + block_rate` becomes NaN ("Avg block rate NaN%").
    return [
        {
            "domain": r["domain"],
            "block_rate": float(r["block_rate"] or 0.0),
            "sample_size": int(r["sample_size"] or 0),
        }
        for r in rows
    ]


@router.get("/routing-history")
def routing_history(db: DbSession, limit: int = Query(50, ge=1, le=500)) -> list[dict]:
    """Recent routing decisions joined with the actual request outcome, so the
    UI can show per-crawl proxy metadata: country, tier, domain, http status,
    and whether the router rotated / switched proxy (the `action`)."""
    rows = db.execute(
        text(
            """
            SELECT d.id, d.block_risk, d.action, d.proxy_type, d.model_version,
                   d.created_at,
                   r.domain, r.geo_country_code, r.tier_used, r.http_status,
                   r.captcha_signal, r.exit_ip, r.extraction_success
            FROM ml_routing_decisions d
            LEFT JOIN request_logs r ON r.id = d.request_log_id
            ORDER BY d.created_at DESC
            LIMIT :limit
            """
        ),
        {"limit": limit},
    ).mappings()
    return [
        {
            "id": str(r["id"]),
            # BUG-4 fix: use `is not None` — Decimal("0") is falsy but legitimate
            "block_risk": float(r["block_risk"]) if r["block_risk"] is not None else None,
            "action": r["action"],
            "proxy_type": r["proxy_type"],
            "model_version": r["model_version"],
            "created_at": r["created_at"].isoformat(),
            # Per-crawl proxy metadata (item 4)
            "domain": r["domain"],
            "country": r["geo_country_code"],
            "tier_used": r["tier_used"],
            "http_status": r["http_status"],
            "captcha": r["captcha_signal"],
            "exit_ip": r["exit_ip"],
            "success": r["extraction_success"],
        }
        for r in rows
    ]
