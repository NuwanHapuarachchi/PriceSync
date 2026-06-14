"""Tests for extractors.amazon — Amazon price extraction."""

from extractors.amazon import extract


class TestAmazonPrice:
    def test_price_whole_class(self):
        html = '<span class="a-price-whole">1,299</span><button>Add to Cart</button>'
        result = extract(html)
        assert result["price"] == 1299.0
        assert result["currency"] == "USD"

    def test_price_whole_no_comma(self):
        html = '<span class="a-price-whole">99</span><p>In Stock</p>'
        result = extract(html)
        assert result["price"] == 99.0

    def test_no_match_falls_to_generic(self):
        html = "<p>$599.99</p><button>Buy Now</button>"
        result = extract(html)
        # Generic extractor should find price
        assert result["price"] == 599.99

    def test_stock_status_included(self):
        html = '<span class="a-price-whole">399</span><p>Only 3 left in stock</p>'
        result = extract(html)
        assert result["stock_status"] == "low_stock"

    def test_out_of_stock_still_extracts(self):
        html = '<span class="a-price-whole">999</span><p>Currently unavailable</p>'
        result = extract(html)
        assert result["price"] == 999.0
        assert result["stock_status"] == "out_of_stock"
