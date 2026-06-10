from sqlalchemy import create_engine

from api.config import settings
from ml.features import FEATURE_COLS, TARGET_COL, load_training_data
from ml.model import ProxyRiskModel


def run_nightly_retrain() -> dict | None:
    engine = create_engine(settings.database_url)
    df = load_training_data(engine, lookback_days=30)
    df = df.dropna(subset=FEATURE_COLS + [TARGET_COL])
    if len(df) < 100:
        print("[ML] Not enough data yet — skipping retrain")
        return None

    X = df[FEATURE_COLS].values
    y = df[TARGET_COL].values
    model = ProxyRiskModel()
    metrics = model.train(X, y)
    print(f"[ML] Retrain complete: {metrics}")
    return metrics
