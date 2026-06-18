"""Proxy routing — ML-assisted risk assessment + action selection.

Fixes SCR-7: caps fallback risk below abort threshold and adds epsilon exploration.
"""

import logging
import random

logger = logging.getLogger(__name__)

RISK_THRESHOLDS = {
    "proceed": 0.25,
    "rotate": 0.50,
    "switch_isp": 0.70,
    "slow_down": 0.85,
    "abort": 0.95,  # Lowered from unreachable 1.01 — aborts are now real
}

# SCR-7 fix: epsilon exploration to prevent death-spiral
EPSILON_PROBE_RATE = 0.05  # 1 in 20 requests skip the abort
MIN_ABORT_SAMPLE_SIZE = 10


def _fallback_risk(features: dict) -> float:
    """Rule-based risk when ML model is unavailable.

    SCR-7 fix: capped at 0.84 to stay below the abort threshold,
    preventing the death-spiral where aborted attempts are logged as
    failures → risk increases → more aborts → forever aborted.
    """
    prior = float(features.get("prior_block_rate_7d") or 0.2)
    if features.get("captcha_signal"):
        prior = max(prior, 0.8)
    if features.get("http_status") in (403, 429, 503):
        prior = max(prior, 0.75)
    # SCR-7 fix: cap below abort threshold
    return round(min(prior, 0.84), 4)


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

    sample_size = int(features.get("prior_sample_size_7d") or 0)
    if sample_size < MIN_ABORT_SAMPLE_SIZE and risk >= RISK_THRESHOLDS["slow_down"]:
        logger.info(
            "Capping ML risk %.4f to slow_down; only %d recent samples",
            risk,
            sample_size,
        )
        risk = RISK_THRESHOLDS["slow_down"] - 0.001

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
        # SCR-7 fix: epsilon probe — occasionally try anyway to collect fresh data
        if random.random() < EPSILON_PROBE_RATE:
            logger.info("Epsilon probe: allowing request despite risk %.4f", risk)
            action = "switch_isp"
            proxy_type = "isp_sticky"
        else:
            action = "abort"
            proxy_type = None

    return {
        "action": action,
        "proxy_type": proxy_type,
        "block_risk": risk,
    }
