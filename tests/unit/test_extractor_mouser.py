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


class TestMouserPriceBreaks:
    def test_price_break_table_picks_unit_price_not_bulk(self):
        # Bulk-quantity row rendered FIRST in the markup — a naive "first price
        # found in text" extractor would wrongly report the $0.057 bulk price
        # as if it were the unit price.
        html = (
            "<div>mouser.com</div>"
            "<table>"
            "<tr><th>Qty</th><th>Price</th></tr>"
            "<tr><td>100+</td><td>$0.057</td></tr>"
            "<tr><td>10+</td><td>$0.082</td></tr>"
            "<tr><td>1+</td><td>$0.10</td></tr>"
            "</table>"
        )
        result = extract(html)
        assert result["price"] == 0.10
        assert result["quantity"] == 1.0
        assert result["price_breaks"][0] == {"quantity": 1.0, "price": 0.10, "currency": "USD"}
