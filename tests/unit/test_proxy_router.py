from proxy.router import get_routing_decision


def test_low_risk_proceeds():
    decision = get_routing_decision(
        {
            "prior_block_rate_7d": 0.1,
            "proxy_type_label": "residential_rotating",
        }
    )
    assert decision["action"] == "proceed"
    assert decision["proxy_type"] == "residential_rotating"


def test_high_risk_aborts():
    decision = get_routing_decision(
        {
            "prior_block_rate_7d": 0.95,
            "captcha_signal": 1,
            "http_status": 403,
        }
    )
    assert decision["action"] in ("abort", "slow_down", "switch_isp")
