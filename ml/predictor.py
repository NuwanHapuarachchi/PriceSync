from ml.features import FEATURE_COLS, encode_proxy_type
from ml.model import ProxyRiskModel


class Predictor:
    def __init__(self) -> None:
        self.model = ProxyRiskModel().load()
        self.is_ready = self.model.model is not None

    def predict_block_risk(self, features: dict) -> float:
        normalized = dict(features)
        if "proxy_type_label" in normalized and "proxy_type" not in normalized:
            normalized["proxy_type"] = encode_proxy_type(normalized.pop("proxy_type_label"))
        elif "proxy_type" in normalized and isinstance(normalized["proxy_type"], str):
            normalized["proxy_type"] = encode_proxy_type(normalized["proxy_type"])
        for col in FEATURE_COLS:
            normalized.setdefault(col, 0)
        return self.model.predict_block_risk(normalized)


predictor = Predictor()
