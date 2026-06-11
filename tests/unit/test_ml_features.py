"""Tests for ml.features — proxy type encoding and feature column definitions."""

from ml.features import FEATURE_COLS, TARGET_COL, encode_proxy_type


class TestEncodeProxyType:
    def test_residential_rotating(self):
        assert encode_proxy_type("residential_rotating") == 0

    def test_isp_sticky(self):
        assert encode_proxy_type("isp_sticky") == 1

    def test_plan_x(self):
        assert encode_proxy_type("plan_x") == 2

    def test_camoufox_maps_to_2(self):
        assert encode_proxy_type("residential_sticky_camoufox") == 2

    def test_unknown_string_defaults_to_0(self):
        assert encode_proxy_type("unknown_type") == 0

    def test_none_defaults_to_0(self):
        assert encode_proxy_type(None) == 0

    def test_empty_string_defaults_to_0(self):
        assert encode_proxy_type("") == 0

    def test_int_passthrough(self):
        assert encode_proxy_type(1) == 1
        assert encode_proxy_type(0) == 0
        assert encode_proxy_type(2) == 2


class TestFeatureColumns:
    def test_feature_cols_count(self):
        assert len(FEATURE_COLS) == 9

    def test_required_columns_present(self):
        assert "domain_hash" in FEATURE_COLS
        assert "proxy_type" in FEATURE_COLS
        assert "geo_country_code" in FEATURE_COLS
        assert "prior_block_rate_7d" in FEATURE_COLS
        assert "prior_captcha_rate_7d" in FEATURE_COLS

    def test_target_column(self):
        assert TARGET_COL == "extraction_success"

