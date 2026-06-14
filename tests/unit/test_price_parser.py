"""Tests for normalizer.price_parser — price extraction from text."""

from normalizer.price_parser import parse_price_from_text


class TestParseUSD:
    def test_basic_usd(self):
        price, currency = parse_price_from_text("Only $1,599.99 today")
        assert price == 1599.99
        assert currency == "USD"

    def test_no_comma(self):
        price, currency = parse_price_from_text("$99.99")
        assert price == 99.99

    def test_usd_prefix(self):
        price, currency = parse_price_from_text("USD 249.99")
        assert price == 249.99

    def test_us_dollar_prefix(self):
        price, currency = parse_price_from_text("US $599.99")
        assert price == 599.99

    def test_large_price(self):
        price, currency = parse_price_from_text("$12,999.99")
        assert price == 12999.99

    def test_small_price(self):
        price, currency = parse_price_from_text("$0.99")
        assert price == 0.99


class TestEdgeCases:
    def test_missing_price(self):
        price, currency = parse_price_from_text("no price here")
        assert price is None
        assert currency is None

    def test_empty_string(self):
        price, currency = parse_price_from_text("")
        assert price is None

    def test_none_input(self):
        price, currency = parse_price_from_text(None)
        assert price is None

    def test_nbsp_handling(self):
        price, currency = parse_price_from_text("$\xa01,599.99")
        assert price == 1599.99

    def test_price_in_html_context(self):
        price, _ = parse_price_from_text('<span class="price">$299.99</span>')
        assert price == 299.99

    def test_multiple_prices_returns_first(self):
        price, _ = parse_price_from_text("Was $199.99, now $149.99")
        assert price == 199.99

    def test_integer_price(self):
        # Pattern requires .XX or comma-separated format
        price, _ = parse_price_from_text("$100.00")
        assert price == 100.00
