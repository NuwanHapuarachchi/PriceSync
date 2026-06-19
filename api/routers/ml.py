"""ML insights router.

Fixes BUG-4: uses `is not None` instead of truthiness check for Decimal("0").
"""

from fastapi import APIRouter, Query
from sqlalchemy import text

from api.dependencies import DbSession

router = APIRouter(prefix="/ml", tags=["ml"])


def _classify_failure(
    success: bool | None,
    error_type: str | None,
    http_status: int | None,
    captcha: bool | None,
    exit_ip: str | None,
) -> tuple[str | None, str | None]:
    if success is None:
        return None, None
    if success:
        return "ok", "scrape succeeded"

    error = (error_type or "").lower()
    if captcha or error == "captcha":
        return "target_block", "site anti-bot or captcha"
    if http_status in (403, 429, 503) or error.startswith("http_"):
        return "target_block", f"site returned HTTP {http_status}" if http_status else error
    if error == "proxy_auth":
        return "proxy", "proxy authentication failed"
    if error in {"timeout", "connection_error", "dns_error"}:
        if exit_ip:
            return "target_or_network", f"{error.replace('_', ' ')} after proxy connected"
        return "proxy_or_network", f"{error.replace('_', ' ')} before HTTP response"
    if error == "dependency_missing":
        return "our_side", "scraper dependency missing"
    if error == "extraction_error":
        return "our_side", "extractor crashed"
    if error == "price_missing":
        return "our_side", "page loaded but no price extracted"
    if error == "protocol_error":
        return "target_or_browser", "HTTP/2 or browser protocol failure"
    if http_status == 200:
        return "our_side", "page loaded but no price extracted"
    if error == "task_error":
        return "our_side", "crawl task failed"
    if error == "unknown" and http_status is None and exit_ip is None:
        return "scraper_or_network", "no HTTP response and no classified error"
    if error:
        return "unknown", error.replace("_", " ")
    return "unknown", "no failure detail recorded"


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
                   COALESCE(r.domain, fallback_r.domain) AS domain,
                   COALESCE(r.geo_country_code, fallback_r.geo_country_code) AS geo_country_code,
                   COALESCE(r.tier_used, fallback_r.tier_used) AS tier_used,
                   COALESCE(r.http_status, fallback_r.http_status) AS http_status,
                   COALESCE(r.captcha_signal, fallback_r.captcha_signal) AS captcha_signal,
                   COALESCE(r.exit_ip, fallback_r.exit_ip) AS exit_ip,
                   COALESCE(r.extraction_success, fallback_r.extraction_success) AS extraction_success,
                   COALESCE(r.error_type, fallback_r.error_type) AS error_type
            FROM ml_routing_decisions d
            LEFT JOIN request_logs r ON r.id = d.request_log_id
            LEFT JOIN LATERAL (
                SELECT rl.domain, rl.geo_country_code, rl.tier_used, rl.http_status,
                       rl.captcha_signal, rl.exit_ip, rl.extraction_success, rl.error_type
                FROM request_logs rl
                WHERE d.request_log_id IS NULL
                  AND (d.proxy_type IS NULL OR rl.proxy_type = d.proxy_type)
                  AND rl.created_at BETWEEN d.created_at - INTERVAL '10 minutes'
                                      AND d.created_at + INTERVAL '10 minutes'
                ORDER BY ABS(EXTRACT(EPOCH FROM (rl.created_at - d.created_at)))
                LIMIT 1
            ) fallback_r ON r.id IS NULL
            ORDER BY d.created_at DESC
            LIMIT :limit
            """
        ),
        {"limit": limit},
    ).mappings()
    results = []
    for r in rows:
        failure_owner, failure_reason = _classify_failure(
            r["extraction_success"],
            r["error_type"],
            r["http_status"],
            r["captcha_signal"],
            r["exit_ip"],
        )
        results.append({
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
            "error_type": r["error_type"],
            "failure_owner": failure_owner,
            "failure_reason": failure_reason,
        })
    return results
