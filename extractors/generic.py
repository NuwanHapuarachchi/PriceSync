from normalizer.price_parser import parse_price_from_text
from normalizer.shipping_parser import parse_shipping_cost
from normalizer.stock_parser import parse_stock_status


def extract(html: str) -> dict:
    price, currency = parse_price_from_text(html)
    return {
        "price": price,
        "currency": currency,
        "stock_status": parse_stock_status(html),
        "shipping_cost": parse_shipping_cost(html),
    }
