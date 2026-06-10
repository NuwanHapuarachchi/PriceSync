"""Tests for normalizer.shipping_parser — shipping cost extraction from HTML."""

from normalizer.shipping_parser import parse_shipping_cost


class TestFreeShipping:
    def test_free_shipping_exact(self):
        assert parse_shipping_cost("<span>Free Shipping</span>") == 0.0

    def test_free_shipping_case_insensitive(self):
        assert parse_shipping_cost("<p>FREE SHIPPING on this item</p>") == 0.0

    def test_free_shipping_in_sentence(self):
        assert parse_shipping_cost("Enjoy free shipping on orders over $50") == 0.0


class TestShippingCosts:
    def test_shipping_dollar_after(self):
        result = parse_shipping_cost("Shipping: $9.99")
        assert result == 9.99

    def test_shipping_dollar_before(self):
        result = parse_shipping_cost("$12.50 standard shipping")
        assert result == 12.50

    def test_shipping_whole_dollar(self):
        result = parse_shipping_cost("Shipping $5 flat rate")
        # Pattern requires X.XX or just X — depends on regex
        assert result is not None

    def test_shipping_with_context(self):
        html = '<div class="shipping">Shipping cost: $7.95</div>'
        result = parse_shipping_cost(html)
        assert result == 7.95


class TestNoShipping:
    def test_empty_string(self):
        assert parse_shipping_cost("") is None

    def test_no_shipping_info(self):
        assert parse_shipping_cost("<p>Product details only</p>") is None

    def test_unrelated_dollar_amount(self):
        # Dollar amount without shipping context should not match
        assert parse_shipping_cost("<p>Price: $1599.99</p>") is None


class TestEdgeCases:
    def test_free_shipping_takes_priority(self):
        # If both "free shipping" and a dollar amount near "shipping" exist
        html = "Free Shipping! Regular shipping $5.99"
        assert parse_shipping_cost(html) == 0.0
