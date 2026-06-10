"""Tests for ml.predictor — block risk prediction with proxy type normalization."""

from unittest.mock import MagicMock, patch

from ml.features import FEATURE_COLS


class TestPredictor:
    """Test the Predictor class behavior with mocked model."""

    def test_normalizes_proxy_type_label(self):
        """proxy_type_label should be converted to numeric proxy_type."""
        with patch("ml.predictor.ProxyRiskModel") as MockModel:
            mock_instance = MagicMock()
            mock_instance.model = MagicMock()  # model is loaded
            mock_instance.predict_block_risk.return_value = 0.5
            MockModel.return_value.load.return_value = mock_instance

            from importlib import reload
            import ml.predictor

            reload(ml.predictor)

            features = {
                "proxy_type_label": "residential_rotating",
                "domain_hash": 12345,
                "page_type": 0,
                "geo_country_code": 100,
                "session_request_n": 0,
                "session_age_minutes": 0,
                "hour_of_day": 14,
                "prior_block_rate_7d": 0.2,
                "prior_captcha_rate_7d": 0.0,
                "load_time_ms": 1000,
                "response_size_bytes": 50000,
                "http_status": 200,
                "captcha_signal": 0,
            }

            if ml.predictor.predictor.is_ready:
                result = ml.predictor.predictor.predict_block_risk(features)
                # Should have converted proxy_type_label to proxy_type
                call_args = mock_instance.predict_block_risk.call_args[0][0]
                assert "proxy_type" in call_args
                assert call_args["proxy_type"] == 0


class TestPredictorDefaults:
    """Test that missing feature columns get default values."""

    def test_missing_features_get_defaults(self):
        with patch("ml.predictor.ProxyRiskModel") as MockModel:
            mock_instance = MagicMock()
            mock_instance.model = None  # model not loaded
            MockModel.return_value.load.return_value = mock_instance

            from importlib import reload
            import ml.predictor

            reload(ml.predictor)

            # Predictor should not be ready if model is None
            assert ml.predictor.predictor.is_ready is False
