from scrapers.base import ScrapeResult


def compute_confidence(result: ScrapeResult, price: float | None, stock: str | None) -> float:
    score = 1.0

    if result.http_status != 200:
        score -= 0.5
    if result.captcha_detected:
        score -= 0.4
    if price is None:
        score -= 0.4
    if stock is None:
        score -= 0.1
    if result.load_time_ms and result.load_time_ms > 10_000:
        score -= 0.1
    if result.response_size_bytes and result.response_size_bytes < 5_000:
        score -= 0.2
    if result.tier_used == 3:
        score += 0.05
    if result.tier_used == 1 and price:
        score += 0.05

    return round(max(0.0, min(1.0, score)), 3)
