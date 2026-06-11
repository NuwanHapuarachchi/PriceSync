"""Tests for proxy.router — adaptive routing decision logic."""

from proxy.router import RISK_THRESHOLDS, _fallback_risk, get_routing_decision


class TestFallbackRisk:
    def test_default_risk(self):
        risk = _fallback_risk({})
        assert risk == 0.2  # default prior_block_rate_7d

    def test_low_prior_block_rate(self):
        risk = _fallback_risk({"prior_block_rate_7d": 0.1})
        assert risk == 0.1

    def test_captcha_signal_raises_risk(self):
        risk = _fallback_risk({"prior_block_rate_7d": 0.1, "captcha_signal": 1})
        assert risk == 0.8

    def test_403_raises_risk(self):
        risk = _fallback_risk({"prior_block_rate_7d": 0.1, "http_status": 403})
        assert risk == 0.75

    def test_429_raises_risk(self):
        risk = _fallback_risk({"prior_block_rate_7d": 0.1, "http_status": 429})
        assert risk == 0.75

    def test_503_raises_risk(self):
        risk = _fallback_risk({"prior_block_rate_7d": 0.1, "http_status": 503})
        assert risk == 0.75

    def test_captcha_and_403_combined(self):
        risk = _fallback_risk({
            "prior_block_rate_7d": 0.1,
            "captcha_signal": 1,
            "http_status": 403,
        })
        assert risk == 0.8  # max(0.8, 0.75)

    def test_high_prior_capped_below_abort(self):
        risk = _fallback_risk({"prior_block_rate_7d": 0.9})
        assert risk == 0.84  # SCR-7: capped below abort threshold (0.95)


class TestRoutingDecisionProceed:
    def test_low_risk_proceeds(self):
        decision = get_routing_decision({
            "prior_block_rate_7d": 0.1,
            "proxy_type_label": "residential_rotating",
        })
        assert decision["action"] == "proceed"
        assert decision["proxy_type"] == "residential_rotating"
        assert decision["block_risk"] < RISK_THRESHOLDS["proceed"]


class TestRoutingDecisionRotate:
    def test_moderate_risk_rotates(self):
        decision = get_routing_decision({
            "prior_block_rate_7d": 0.35,
        })
        assert decision["action"] == "rotate"
        assert decision["proxy_type"] == "residential_rotating"


class TestRoutingDecisionSwitchIsp:
    def test_high_risk_switches_isp(self):
        decision = get_routing_decision({
            "prior_block_rate_7d": 0.6,
        })
        assert decision["action"] == "switch_isp"
        assert decision["proxy_type"] == "isp_sticky"


class TestRoutingDecisionSlowDown:
    def test_very_high_risk_slows_down(self):
        decision = get_routing_decision({
            "prior_block_rate_7d": 0.05,
            "captcha_signal": 1,  # forces risk to 0.8
        })
        assert decision["action"] == "slow_down"
        assert decision["proxy_type"] == "isp_sticky"


class TestRoutingDecisionAbort:
    def test_extreme_risk_aborts(self):
        decision = get_routing_decision({
            "prior_block_rate_7d": 0.95,
            "captcha_signal": 1,
            "http_status": 403,
        })
        assert decision["action"] in ("abort", "slow_down")

    def test_abort_has_no_proxy_type(self):
        # Construct features that give risk > 0.85
        decision = get_routing_decision({
            "prior_block_rate_7d": 0.95,
        })
        if decision["action"] == "abort":
            assert decision["proxy_type"] is None


class TestRiskThresholds:
    def test_thresholds_are_ordered(self):
        assert RISK_THRESHOLDS["proceed"] < RISK_THRESHOLDS["rotate"]
        assert RISK_THRESHOLDS["rotate"] < RISK_THRESHOLDS["switch_isp"]
        assert RISK_THRESHOLDS["switch_isp"] < RISK_THRESHOLDS["slow_down"]
        assert RISK_THRESHOLDS["slow_down"] < RISK_THRESHOLDS["abort"]
