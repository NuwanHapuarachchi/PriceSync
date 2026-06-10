from decimal import Decimal

# MVP: static FX table; production would use a rates API
FX_TO_USD = {
    "USD": Decimal("1"),
    "GBP": Decimal("1.27"),
    "EUR": Decimal("1.08"),
    "SGD": Decimal("0.74"),
}


def normalize_price(price: float | Decimal | None, currency: str | None) -> Decimal | None:
    if price is None:
        return None
    cur = (currency or "USD").upper()
    rate = FX_TO_USD.get(cur, Decimal("1"))
    return (Decimal(str(price)) * rate).quantize(Decimal("0.0001"))


def compute_total_landed(price_usd: Decimal | None, shipping: float | Decimal | None) -> Decimal | None:
    if price_usd is None:
        return None
    ship = Decimal(str(shipping or 0))
    return (price_usd + ship).quantize(Decimal("0.0001"))
