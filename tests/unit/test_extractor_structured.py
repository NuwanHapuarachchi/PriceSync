"""Tests for the shared schema.org JSON-LD / meta-tag price extractor.

Pure stdlib (the extractor uses only json + re), so these run without browser deps.
"""

from extractors.structured import extract


def _wrap(jsonld: str) -> str:
    return f'<html><head><script type="application/ld+json">{jsonld}</script></head><body></body></html>'


def test_real_bhphoto_shape():
    # Mirrors the real B&H JSON-LD observed in production.
    html = _wrap(
        '{"@type":"Product","name":"Sony WH-1000XM5","offers":{"@type":"Offer",'
        '"itemCondition":"https://schema.org/NewCondition","priceCurrency":"USD",'
        '"price":"44.00","availability":"https://schema.org/InStock"}}'
    )
    out = extract(html)
    assert out["price"] == 44.0
    assert out["currency"] == "USD"
    assert out["stock_status"] == "in_stock"


def test_graph_wrapper():
    html = _wrap(
        '{"@context":"https://schema.org","@graph":['
        '{"@type":"BreadcrumbList"},'
        '{"@type":"Product","offers":{"price":1299.99,"priceCurrency":"USD",'
        '"availability":"https://schema.org/OutOfStock"}}]}'
    )
    out = extract(html)
    assert out["price"] == 1299.99
    assert out["stock_status"] == "out_of_stock"


def test_offers_as_list_takes_first_valid():
    html = _wrap(
        '{"@type":"Product","offers":[{"priceCurrency":"USD","price":"249.99",'
        '"availability":"https://schema.org/InStock"},{"price":"259.99"}]}'
    )
    out = extract(html)
    assert out["price"] == 249.99


def test_aggregate_offer_low_price():
    html = _wrap(
        '{"@type":"Product","offers":{"@type":"AggregateOffer","lowPrice":"199.00",'
        '"highPrice":"299.00","priceCurrency":"USD"}}'
    )
    out = extract(html)
    assert out["price"] == 199.0


def test_price_specification_nested():
    html = _wrap(
        '{"@type":"Product","offers":{"@type":"Offer",'
        '"priceSpecification":{"price":"89.95","priceCurrency":"USD"}}}'
    )
    out = extract(html)
    assert out["price"] == 89.95


def test_capitalized_schema_offer_keys():
    html = _wrap(
        '{"@type":"Product","Offers":[{"Availability":"https://schema.org/Discontinued",'
        '"PriceCurrency":"AUD","Price":3299.00,"@type":"Offer"}]}'
    )
    out = extract(html)
    assert out["price"] == 3299.0
    assert out["currency"] == "AUD"
    assert out["stock_status"] == "out_of_stock"


def test_itemprop_visible_hero_price():
    html = (
        '<section><span itemProp="priceCurrency">USD</span>'
        '<span itemProp="price" data-seo-id="hero-price">Now $2,345.00</span></section>'
    )
    out = extract(html)
    assert out["price"] == 2345.0
    assert out["currency"] == "USD"


def test_price_with_thousands_comma():
    html = _wrap('{"@type":"Product","offers":{"price":"1,599.99","priceCurrency":"USD"}}')
    assert extract(html)["price"] == 1599.99


def test_meta_tag_fallback_when_no_jsonld():
    html = (
        '<html><head>'
        '<meta property="product:price:amount" content="129.99">'
        '<meta property="product:price:currency" content="USD">'
        '<meta property="product:availability" content="in stock">'
        '</head><body></body></html>'
    )
    out = extract(html)
    assert out["price"] == 129.99
    assert out["currency"] == "USD"
    assert out["stock_status"] == "in_stock"


def test_visible_out_of_stock_fallback_when_structured_stock_missing():
    html = (
        _wrap('{"@type":"Product","offers":{"price":"2345.00","priceCurrency":"USD"}}')
        + "<body><h2>Sorry, this item is out of stock</h2></body>"
    )
    out = extract(html)
    assert out["price"] == 2345.0
    assert out["stock_status"] == "out_of_stock"


def test_no_structured_price_returns_none():
    # A page with dollar amounts in text but no JSON-LD/meta must NOT guess a price.
    html = "<html><body><div>As low as $44.00/mo financing</div><div>$1,234</div></body></html>"
    out = extract(html)
    assert out["price"] is None
    assert out["stock_status"] is None


def test_malformed_jsonld_does_not_crash():
    html = _wrap('{not valid json,,,}')
    out = extract(html)
    assert out["price"] is None


def test_empty_html():
    out = extract("")
    assert out == {
        "price": None,
        "currency": None,
        "stock_status": None,
        "shipping_cost": None,
        "quantity": None,
        "price_breaks": None,
    }


def test_single_offer_defaults_to_quantity_one():
    html = _wrap('{"@type":"Product","offers":{"price":"44.00","priceCurrency":"USD"}}')
    out = extract(html)
    assert out["price"] == 44.0
    assert out["quantity"] == 1.0
    assert out["price_breaks"] is None


def test_quantity_price_breaks_pick_unit_price_not_bulk_price():
    # Price-break offers (1 -> $0.10, 10 -> $0.082, 100 -> $0.057), as published
    # by electronics distributors. The canonical price must be the qty=1 price,
    # not the cheapest bulk-quantity offer.
    html = _wrap(
        '{"@type":"Product","offers":['
        '{"@type":"Offer","price":"0.057","priceCurrency":"USD",'
        '"eligibleQuantity":{"@type":"QuantitativeValue","value":"100"}},'
        '{"@type":"Offer","price":"0.10","priceCurrency":"USD",'
        '"eligibleQuantity":{"@type":"QuantitativeValue","value":"1"}},'
        '{"@type":"Offer","price":"0.082","priceCurrency":"USD",'
        '"eligibleQuantity":{"@type":"QuantitativeValue","value":"10"}}'
        ']}'
    )
    out = extract(html)
    assert out["price"] == 0.10
    assert out["quantity"] == 1.0
    assert out["price_breaks"] == [
        {"quantity": 1.0, "price": 0.10, "currency": "USD"},
        {"quantity": 10.0, "price": 0.082, "currency": "USD"},
        {"quantity": 100.0, "price": 0.057, "currency": "USD"},
    ]
