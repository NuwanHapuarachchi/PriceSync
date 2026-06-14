"""ML model — XGBoost binary classifier for proxy block risk prediction.

Fixes ML-4: class-count guard + random_state for stratified split.
"""

from pathlib import Path

import joblib
import logging
import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from ml.features import FEATURE_COLS

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).parent / "artifacts" / "proxy_risk_model.joblib"


class ProxyRiskModel:
    def __init__(self) -> None:
        self.model: XGBClassifier | None = None

    def train(self, X: np.ndarray, y: np.ndarray) -> dict:
        # ML-4 fix: guard against imbalanced classes that break stratify
        unique, counts = np.unique(y, return_counts=True)
        if len(unique) < 2:
            logger.warning("Only one class present (value=%s, count=%d) — skipping training", unique[0], counts[0])
            return {"skipped": True, "reason": "single_class", "n_rows": len(y)}
        if min(counts) < 2:
            logger.warning("Class with <2 members — using non-stratified split")
            X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.2, random_state=42)
        else:
            X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

        self.model = XGBClassifier(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            eval_metric="auc",
            early_stopping_rounds=20,
        )
        self.model.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], verbose=False)
        preds = self.model.predict_proba(X_val)[:, 1]
        auc = roc_auc_score(y_val, preds)
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.model, MODEL_PATH)
        logger.info("Model saved to %s (AUC=%.4f, n_train=%d)", MODEL_PATH, auc, len(X_tr))
        return {"val_auc": round(float(auc), 4), "n_train": len(X_tr)}

    def load(self) -> "ProxyRiskModel":
        if MODEL_PATH.exists():
            self.model = joblib.load(MODEL_PATH)
        return self

    def predict_block_risk(self, features: dict) -> float:
        if self.model is None:
            raise RuntimeError("Model not loaded")
        row = []
        for col in FEATURE_COLS:
            value = features.get(col, 0)
            row.append(value)
        X = np.array([row])
        success_prob = float(self.model.predict_proba(X)[0][1])
        return round(1.0 - success_prob, 4)
