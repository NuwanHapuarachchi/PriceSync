from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class ScrapeResult:
    url: str
    success: bool
    price: float | None = None
    quantity: float | None = None
    price_breaks: list[dict] | None = None
    currency: str | None = None
    stock_status: str | None = None
    shipping_cost: float | None = None
    raw_html: str | None = None
    screenshot_path: str | None = None
    confidence: float = 0.0
    http_status: int | None = None
    load_time_ms: int | None = None
    response_size_bytes: int | None = None
    captcha_detected: bool = False
    proxy_type: str | None = None
    session_id: str | None = None
    tier_used: int | None = None
    error: str | None = None
    # Best-effort proxy exit IP + the proxy URL used (for per-attempt stats).
    exit_ip: str | None = None
    proxy_url: str | None = None
    scraped_at: datetime = field(default_factory=lambda: datetime.now(UTC))
