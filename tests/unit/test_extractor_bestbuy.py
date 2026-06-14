"""Tests for extractors.bestbuy — BestBuy price extraction."""

from extractors.bestbuy import extract


class TestBestBuyPrice:
    def test_price_view_customer_price(self):
        html = '<div class="priceView-customer-price"><span>$1,199.99</span></div><button>Add to Cart</button>'
        result = extract(html)
        assert result["price"] == 1199.99
        assert result["currency"] == "USD"

    def test_no_match_falls_to_generic(self):
        html = "<p>$299.99</p><button>Add to Cart</button>"
        result = extract(html)
        assert result["price"] == 299.99

    def test_stock_status_included(self):
        html = '<div class="priceView-customer-price"><span>$499.99</span></div><p>Sold Out</p>'
        result = extract(html)
        assert result["price"] == 499.99
        assert result["stock_status"] == "out_of_stock"
