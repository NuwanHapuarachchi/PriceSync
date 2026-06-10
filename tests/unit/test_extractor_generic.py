"""Tests for extractors.generic — fallback heuristic extraction."""

from extractors.generic import extract


class TestGenericExtract:
    def test_extracts_price(self):
        html = "<p>Only $1,599.99 today</p>"
        result = extract(html)
        assert result["price"] == 1599.99
        assert result["currency"] == "USD"

    def test_extracts_stock_status(self):
        html = "<p>$99.99</p><button>Add to Cart</button>"
        result = extract(html)
        assert result["stock_status"] == "in_stock"

    def test_extracts_shipping_cost(self):
        html = "<p>$99.99</p><span>Free Shipping</span>"
        result = extract(html)
        assert result["shipping_cost"] == 0.0

    def test_no_price_in_html(self):
        html = "<p>No pricing information available</p>"
        result = extract(html)
        assert result["price"] is None
        assert result["currency"] is None

    def test_all_fields_present(self):
        html = """
        <p>$249.99</p>
        <span>In Stock</span>
        <span>Free Shipping</span>
        """
        result = extract(html)
        assert "price" in result
        assert "currency" in result
        assert "stock_status" in result
        assert "shipping_cost" in result

    def test_empty_html(self):
        result = extract("")
        assert result["price"] is None
        assert result["stock_status"] is None
