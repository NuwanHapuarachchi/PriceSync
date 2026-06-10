from fastapi import APIRouter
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
    return [dict(r) for r in rows]


@router.get("/routing-history")
def routing_history(db: DbSession, limit: int = 50) -> list[dict]:
    decisions = db.scalars(
        select(MlRoutingDecision).order_by(MlRoutingDecision.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": d.id,
            "block_risk": float(d.block_risk) if d.block_risk else None,
            "action": d.action,
            "proxy_type": d.proxy_type,
            "model_version": d.model_version,
            "created_at": d.created_at.isoformat(),
        }
        for d in decisions
    ]
