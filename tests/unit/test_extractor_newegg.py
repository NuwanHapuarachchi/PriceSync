"""Tests for extractors.newegg — Newegg price extraction."""

from extractors.newegg import extract


class TestNeweggFinalPrice:
    def test_json_final_price(self):
        html = '<script>"finalPrice": 1599.99</script><button>Add to Cart</button>'
        result = extract(html)
        assert result["price"] == 1599.99
        assert result["currency"] == "USD"

    def test_json_final_price_with_spaces(self):
        html = '<script>"finalPrice" :  999.00</script><p>In Stock</p>'
        result = extract(html)
        assert result["price"] == 999.00


class TestNeweggPriceCurrent:
    def test_price_current_class(self):
        html = """
        <li class="price-current" data-price="1599.99">
            <strong>$</strong>1,599<sup>.99</sup>
        </li>
        <button>Add to Cart</button>
        """
        result = extract(html)
        # Should match via the strong>$</strong> pattern
        assert result["price"] == 1599.99

    def test_price_current_new_markup(self):
        # Real Newegg markup as of 2026: $ sits BEFORE <strong>, digits inside.
        # Captured live from an LG 27GL850-B product page.
        html = (
            '<li class="price-current"><span class="price-current-label"></span>'
            '$<strong>145</strong><sup>.99</sup>&nbsp;</li>'
            '<button>Add to Cart</button>'
        )
        result = extract(html)
        assert result["price"] == 145.99
        assert result["currency"] == "USD"

    def test_price_current_beats_accessory_final_price(self):
        # Recommendation modules embed a cheaper finalPrice that appears first in
        # the HTML; the dedicated price-current element must win over it.
        html = (
            '<script>"finalPrice": 26.89</script>'
            '<li class="price-current"><span class="price-current-label"></span>'
            '$<strong>145</strong><sup>.99</sup></li>'
        )
        result = extract(html)
        assert result["price"] == 145.99


class TestNeweggJsonLd:
    def test_structured_data_offers(self):
        html = """
        <script type="application/ld+json">
        {"@type": "Product", "offers": {"price": "299.99", "priceCurrency": "USD"}}
        </script>
        <button>Add to Cart</button>
        """
        result = extract(html)
        assert result["price"] == 299.99
        assert result["currency"] == "USD"

    def test_structured_data_offers_list(self):
        html = """
        <script type="application/ld+json">
        {"@type": "Product", "offers": [{"price": "499.99", "priceCurrency": "USD"}]}
        </script>
        <p>In Stock</p>
        """
        result = extract(html)
        assert result["price"] == 499.99

    def test_malformed_json_ld_falls_back(self):
        html = """
        <script type="application/ld+json">{invalid json</script>
        <p>Price: $199.99</p>
        <button>Add to Cart</button>
        """
        result = extract(html)
        # Should fall back to generic extractor
        assert result["price"] == 199.99


class TestNeweggFallback:
    def test_no_newegg_specific_matches(self):
        html = "<p>$549.99</p><button>Add to Cart</button>"
        result = extract(html)
        # Falls through to generic extractor
        assert result["price"] == 549.99

    def test_stock_status_passthrough(self):
        html = '<script>"finalPrice": 99.99</script><p>Out of Stock</p>'
        result = extract(html)
        assert result["stock_status"] == "out_of_stock"
