"""ML feature definitions and training data loader.

Fixes ML-1: removes target-leaked features (http_status, captcha_signal, load_time_ms, response_size_bytes).
Fixes ML-2: uses deterministic hash (md5-based) consistent with serving code.
Fixes ML-5: COALESCE for cold-start domain NULLs to match serving default 0.2.
"""

import hashlib

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

# ML-1 fix: removed post-response features that leak the target label
# (http_status, captcha_signal, load_time_ms, response_size_bytes)
FEATURE_COLS = [
    "domain_hash",
    "page_type",
    "proxy_type",
    "geo_country_code",
    "session_request_n",
    "session_age_minutes",
    "hour_of_day",
    "prior_block_rate_7d",
    "prior_captcha_rate_7d",
]

TARGET_COL = "extraction_success"

PROXY_TYPE_ENCODING = {
    "residential_rotating": 0,
    "isp_sticky": 1,
    "plan_x": 2,
    "residential_sticky_camoufox": 2,
}


def encode_proxy_type(value: str | int | None) -> int:
    if isinstance(value, int):
        return value
    if not value:
        return 0
    return PROXY_TYPE_ENCODING.get(value, 0)


def deterministic_hash(s: str) -> int:
    """ML-2 fix: deterministic hash consistent across processes/runs.

    Uses MD5 (not Python hash() which is randomized per PYTHONHASHSEED).
    Must match the serving-side implementation in crawl.py.
    """
    return int(hashlib.md5(s.encode()).hexdigest(), 16) % (10**9)


def load_training_data(engine: Engine, lookback_days: int = 30) -> pd.DataFrame:
    # ML-2 fix: uses md5-based hash for domain/geo to match serving code
    query = text(
        """
        SELECT
            ('x' || left(md5(domain), 8))::bit(32)::int::bigint AS domain_hash,
            COALESCE(page_type, 0) AS page_type,
            CASE proxy_type
                WHEN 'residential_rotating' THEN 0
                WHEN 'isp_sticky' THEN 1
                WHEN 'plan_x' THEN 2
                WHEN 'residential_sticky_camoufox' THEN 2
                ELSE 0
            END AS proxy_type,
            COALESCE(('x' || left(md5(COALESCE(geo_country_code, 'US')), 8))::bit(32)::int::bigint, 0) AS geo_country_code,
            COALESCE(session_request_n, 0) AS session_request_n,
            COALESCE(session_age_minutes, 0) AS session_age_minutes,
            EXTRACT(HOUR FROM created_at)::int AS hour_of_day,
            COALESCE(
                AVG(CASE WHEN NOT extraction_success THEN 1.0 ELSE 0.0 END)
                    OVER (PARTITION BY domain, proxy_type
                          ORDER BY created_at
                          ROWS BETWEEN 10000 PRECEDING AND 1 PRECEDING),
                0.2
            ) AS prior_block_rate_7d,
            COALESCE(
                AVG(CASE WHEN captcha_signal THEN 1.0 ELSE 0.0 END)
                    OVER (PARTITION BY domain, proxy_type
                          ORDER BY created_at
                          ROWS BETWEEN 10000 PRECEDING AND 1 PRECEDING),
                0.0
            ) AS prior_captcha_rate_7d,
            extraction_success::int
        FROM request_logs
        WHERE created_at > NOW() - MAKE_INTERVAL(days => :lookback_days)
        ORDER BY created_at
        """
    )
    return pd.read_sql(query, engine, params={"lookback_days": lookback_days})
