"""ML predictor — wrapper that handles feature encoding and model loading.

Fixes ML-3: re-checks model file mtime per call and reloads on change.
"""

import logging
import os

from ml.features import FEATURE_COLS, encode_proxy_type
from ml.model import MODEL_PATH, ProxyRiskModel

logger = logging.getLogger(__name__)


class Predictor:
    def __init__(self) -> None:
        self.model = ProxyRiskModel().load()
        self.is_ready = self.model.model is not None
        self._last_mtime: float | None = None
        if MODEL_PATH.exists():
            self._last_mtime = os.path.getmtime(MODEL_PATH)

    def _maybe_reload(self) -> None:
        """ML-3 fix: check model file mtime and reload if changed."""
        if not MODEL_PATH.exists():
            return
        current_mtime = os.path.getmtime(MODEL_PATH)
        if self._last_mtime is None or current_mtime > self._last_mtime:
            logger.info("Model file changed (mtime %.0f → %.0f), reloading...",
                        self._last_mtime or 0, current_mtime)
            self.model = ProxyRiskModel().load()
            self.is_ready = self.model.model is not None
            self._last_mtime = current_mtime

    def predict_block_risk(self, features: dict) -> float:
        self._maybe_reload()
        normalized = dict(features)
        if "proxy_type_label" in normalized and "proxy_type" not in normalized:
            normalized["proxy_type"] = encode_proxy_type(normalized.pop("proxy_type_label"))
        elif "proxy_type" in normalized and isinstance(normalized["proxy_type"], str):
            normalized["proxy_type"] = encode_proxy_type(normalized["proxy_type"])
        for col in FEATURE_COLS:
            normalized.setdefault(col, 0)
        return self.model.predict_block_risk(normalized)


predictor = Predictor()
