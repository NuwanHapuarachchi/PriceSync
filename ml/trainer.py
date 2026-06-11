"""ML trainer — nightly retrain task.

Fixes C2: uses logging instead of print().
"""

import logging

from sqlalchemy import create_engine

from api.config import settings
from ml.features import FEATURE_COLS, TARGET_COL, load_training_data
from ml.model import ProxyRiskModel

logger = logging.getLogger(__name__)


def run_nightly_retrain() -> dict | None:
    engine = create_engine(settings.database_url)
    df = load_training_data(engine, lookback_days=30)
    df = df.dropna(subset=FEATURE_COLS + [TARGET_COL])
    if len(df) < 100:
        logger.info("[ML] Not enough data yet (%d rows) — skipping retrain", len(df))
        return None

    X = df[FEATURE_COLS].values
    y = df[TARGET_COL].values
    model = ProxyRiskModel()
    metrics = model.train(X, y)
    logger.info("[ML] Retrain complete: %s", metrics)
    return metrics
