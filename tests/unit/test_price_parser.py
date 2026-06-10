from normalizer.price_parser import parse_price_from_text


def test_parse_usd_price():
    price, currency = parse_price_from_text("Only $1,599.99 today")
    assert price == 1599.99
    assert currency == "USD"


def test_parse_missing_price():
    price, currency = parse_price_from_text("no price here")
    assert price is None
    assert currency is None
