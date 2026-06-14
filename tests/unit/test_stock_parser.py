"""Tests for normalizer.stock_parser — stock status detection from HTML."""

from normalizer.stock_parser import parse_stock_status


class TestOutOfStock:
    def test_out_of_stock_exact(self):
        assert parse_stock_status("<span>Out of Stock</span>") == "out_of_stock"

    def test_sold_out(self):
        assert parse_stock_status("<div>Sold Out</div>") == "out_of_stock"

    def test_unavailable(self):
        assert parse_stock_status("<p>This item is currently unavailable</p>") == "out_of_stock"

    def test_notify_me(self):
        assert parse_stock_status('<button>Notify Me when available</button>') == "out_of_stock"

    def test_case_insensitive(self):
        assert parse_stock_status("<b>OUT OF STOCK</b>") == "out_of_stock"


class TestLowStock:
    def test_only_n_left(self):
        assert parse_stock_status("<span>Only 3 left in stock</span>") == "low_stock"

    def test_low_stock_text(self):
        assert parse_stock_status("<div>Low Stock - order soon</div>") == "low_stock"

    def test_limited_stock(self):
        assert parse_stock_status("<p>Limited Stock available</p>") == "low_stock"


class TestInStock:
    def test_in_stock_text(self):
        assert parse_stock_status("<span>In Stock</span>") == "in_stock"

    def test_add_to_cart_button(self):
        assert parse_stock_status('<button>Add to Cart</button>') == "in_stock"

    def test_buy_now_button(self):
        assert parse_stock_status('<button>Buy Now</button>') == "in_stock"

    def test_case_insensitive(self):
        assert parse_stock_status("<p>IN STOCK</p>") == "in_stock"


class TestNoSignal:
    def test_empty_html(self):
        assert parse_stock_status("") is None

    def test_no_stock_info(self):
        assert parse_stock_status("<html><body><p>Product details</p></body></html>") is None

    def test_unrelated_text(self):
        assert parse_stock_status("<div>This is a great product</div>") is None


class TestPriority:
    """Out of stock should take priority if both signals exist (edge case)."""

    def test_out_beats_in(self):
        html = "<p>Out of Stock</p><button>Add to Cart</button>"
        assert parse_stock_status(html) == "out_of_stock"

    def test_low_beats_in(self):
        html = "<p>Only 2 left in stock</p><button>Add to Cart</button>"
        # out patterns checked first, then low, then in
        assert parse_stock_status(html) == "low_stock"
