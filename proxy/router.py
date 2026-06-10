import logging

logger = logging.getLogger(__name__)

RISK_THRESHOLDS = {
    "proceed": 0.25,
    "rotate": 0.50,
    "switch_isp": 0.70,
    "slow_down": 0.85,
    "abort": 1.01,
}

PROXY_TYPE_MAP = {
    "residential_rotating": 0,
    "isp_sticky": 1,
    "plan_x": 2,
}


def _fallback_risk(features: dict) -> float:
    """Rule-based risk when ML model is unavailable."""
    prior = float(features.get("prior_block_rate_7d") or 0.2)
    if features.get("captcha_signal"):
        prior = max(prior, 0.8)
    if features.get("http_status") in (403, 429, 503):
        prior = max(prior, 0.75)
    return round(prior, 4)


def get_routing_decision(features: dict) -> dict:
    try:
        from ml.predictor import predictor

        if predictor.is_ready:
            risk = predictor.predict_block_risk(features)
        else:
            risk = _fallback_risk(features)
    except Exception:
        logger.warning("ML predictor unavailable, using rule-based fallback", exc_info=True)
        risk = _fallback_risk(features)

    if risk < RISK_THRESHOLDS["proceed"]:
        action = "proceed"
        proxy_type = features.get("proxy_type_label", "residential_rotating")
    elif risk < RISK_THRESHOLDS["rotate"]:
        action = "rotate"
        proxy_type = "residential_rotating"
    elif risk < RISK_THRESHOLDS["switch_isp"]:
        action = "switch_isp"
        proxy_type = "isp_sticky"
    elif risk < RISK_THRESHOLDS["slow_down"]:
        action = "slow_down"
        proxy_type = "isp_sticky"
    else:
        action = "abort"
        proxy_type = None

    return {
        "action": action,
        "proxy_type": proxy_type,
        "block_risk": risk,
    }
