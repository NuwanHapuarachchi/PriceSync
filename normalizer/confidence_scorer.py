from scrapers.base import ScrapeResult

# A qty=1 price differing from the SKU/domain's recent median by more than this
# multiple is treated as a likely extraction error (e.g. a bulk/quantity-break
# price picked up instead of the unit price) rather than a genuine price move.
HISTORY_DEVIATION_THRESHOLD = 5.0


def compute_confidence(
    result: ScrapeResult,
    price: float | None,
    stock: str | None,
    history_median: float | None = None,
) -> float:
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

    if price is not None and history_median and history_median > 0:
        ratio = price / history_median
        if ratio >= HISTORY_DEVIATION_THRESHOLD or ratio <= 1 / HISTORY_DEVIATION_THRESHOLD:
            score -= 0.4

    return round(max(0.0, min(1.0, score)), 3)
