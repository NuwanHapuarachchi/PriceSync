import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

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
    "load_time_ms",
    "response_size_bytes",
    "http_status",
    "captcha_signal",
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


def load_training_data(engine: Engine, lookback_days: int = 30) -> pd.DataFrame:
    query = text(
        """
        SELECT
            abs(hashtext(domain))::bigint AS domain_hash,
            COALESCE(page_type, 0) AS page_type,
            CASE proxy_type
                WHEN 'residential_rotating' THEN 0
                WHEN 'isp_sticky' THEN 1
                WHEN 'plan_x' THEN 2
                WHEN 'residential_sticky_camoufox' THEN 2
                ELSE 0
            END AS proxy_type,
            COALESCE(abs(hashtext(geo_country_code)), 0)::bigint AS geo_country_code,
            COALESCE(session_request_n, 0) AS session_request_n,
            COALESCE(session_age_minutes, 0) AS session_age_minutes,
            EXTRACT(HOUR FROM created_at)::int AS hour_of_day,
            AVG(CASE WHEN NOT extraction_success THEN 1.0 ELSE 0.0 END)
                OVER (PARTITION BY domain, proxy_type
                      ORDER BY created_at
                      ROWS BETWEEN 10000 PRECEDING AND 1 PRECEDING)
                AS prior_block_rate_7d,
            AVG(CASE WHEN captcha_signal THEN 1.0 ELSE 0.0 END)
                OVER (PARTITION BY domain, proxy_type
                      ORDER BY created_at
                      ROWS BETWEEN 10000 PRECEDING AND 1 PRECEDING)
                AS prior_captcha_rate_7d,
            COALESCE(load_time_ms, 0) AS load_time_ms,
            COALESCE(response_size_bytes, 0) AS response_size_bytes,
            COALESCE(http_status, 0) AS http_status,
            captcha_signal::int,
            extraction_success::int
        FROM request_logs
        WHERE created_at > NOW() - MAKE_INTERVAL(days => :lookback_days)
        ORDER BY created_at
        """
    )
    return pd.read_sql(query, engine, params={"lookback_days": lookback_days})
