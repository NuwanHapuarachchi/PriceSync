"""Tests for api.services.price_normalizer — FX conversion and total landed cost."""

from decimal import Decimal

from api.services.price_normalizer import compute_total_landed, normalize_price


class TestNormalizePrice:
    def test_usd_passthrough(self):
        result = normalize_price(100.0, "USD")
        assert result == Decimal("100.0000")

    def test_gbp_conversion(self):
        result = normalize_price(100.0, "GBP")
        assert result == Decimal("127.0000")

    def test_eur_conversion(self):
        result = normalize_price(100.0, "EUR")
        assert result == Decimal("108.0000")

    def test_sgd_conversion(self):
        result = normalize_price(100.0, "SGD")
        assert result == Decimal("74.0000")

    def test_unknown_currency_defaults_to_1(self):
        result = normalize_price(100.0, "JPY")
        assert result == Decimal("100.0000")

    def test_none_price_returns_none(self):
        assert normalize_price(None, "USD") is None

    def test_none_currency_defaults_to_usd(self):
        result = normalize_price(50.0, None)
        assert result == Decimal("50.0000")

    def test_decimal_input(self):
        result = normalize_price(Decimal("99.99"), "USD")
        assert result == Decimal("99.9900")

    def test_case_insensitive_currency(self):
        result = normalize_price(100.0, "usd")
        assert result == Decimal("100.0000")

    def test_case_insensitive_gbp(self):
        result = normalize_price(100.0, "gbp")
        assert result == Decimal("127.0000")


class TestComputeTotalLanded:
    def test_price_plus_shipping(self):
        result = compute_total_landed(Decimal("100.0000"), 9.99)
        assert result == Decimal("109.9900")

    def test_price_with_zero_shipping(self):
        result = compute_total_landed(Decimal("100.0000"), 0)
        assert result == Decimal("100.0000")

    def test_price_with_none_shipping(self):
        result = compute_total_landed(Decimal("100.0000"), None)
        assert result == Decimal("100.0000")

    def test_none_price_returns_none(self):
        assert compute_total_landed(None, 9.99) is None

    def test_decimal_shipping(self):
        result = compute_total_landed(Decimal("50.0000"), Decimal("5.50"))
        assert result == Decimal("55.5000")
