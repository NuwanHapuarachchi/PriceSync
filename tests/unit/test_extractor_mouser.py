"""Tests for extractors.mouser — Mouser Electronics price extraction."""

from extractors.mouser import extract


class TestMouserDataPrice:
    def test_data_price_attribute(self):
        html = '<div data-price="24.99">mouser.com product</div><button>Add to Cart</button>'
        result = extract(html)
        assert result["price"] == 24.99
        assert result["currency"] == "USD"

    def test_no_data_price_falls_to_generic(self):
        html = '<p>mouser.com - $14.99</p><button>Add to Cart</button>'
        result = extract(html)
        assert result["price"] == 14.99

    def test_non_mouser_page_uses_generic(self):
        html = '<div data-price="24.99">example.com product</div>'
        result = extract(html)
        # data-price attribute not searched if mouser.com not in HTML
        # Falls through to generic extractor
        assert result is not None

    def test_stock_status_included(self):
        html = '<div data-price="9.99">mouser.com</div><p>In Stock</p>'
        result = extract(html)
        assert result["stock_status"] == "in_stock"
