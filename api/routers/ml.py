"""ML insights router.

Fixes BUG-4: uses `is not None` instead of truthiness check for Decimal("0").
"""

from fastapi import APIRouter, Query
from sqlalchemy import select, text

from api.dependencies import DbSession
from api.models.ml_routing_decision import MlRoutingDecision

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
            "block_rate": float(r["block_rate"]) if r["block_rate"] is not None else 0.0,
            "sample_size": int(r["sample_size"]),
        }
        for r in rows
    ]


@router.get("/routing-history")
def routing_history(db: DbSession, limit: int = Query(50, ge=1, le=500)) -> list[dict]:
    decisions = db.scalars(
        select(MlRoutingDecision).order_by(MlRoutingDecision.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": d.id,
            # BUG-4 fix: use `is not None` — Decimal("0") is falsy but legitimate
            "block_risk": float(d.block_risk) if d.block_risk is not None else None,
            "action": d.action,
            "proxy_type": d.proxy_type,
            "model_version": d.model_version,
            "created_at": d.created_at.isoformat(),
        }
        for d in decisions
    ]
