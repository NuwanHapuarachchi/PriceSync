from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    postgres_user: str = "pricesync"
    postgres_password: str = "changeme"
    postgres_db: str = "pricesync"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    redis_url: str = "redis://localhost:6379/0"

    # --- Proxy gateway (the host:port the scrapers actually connect through) ---
    # These are the credentials/host for the LIVE proxy connection. If you are NOT
    # using auto-provisioning, set torch_username/torch_password to a sub-user you
    # created by hand in the Torch dashboard.
    torch_username: str = ""
    torch_password: str = ""
    torch_api_key: str = ""  # reseller Bearer token (control plane)
    torch_host_residential: str = "nsstandard.x.proxiess.com"
    torch_port_residential: int = 9000
    # Optional per-country gateway override map. Torch Standard uses regional
    # gateway hosts, so Asia/EU countries should not all go through the US host.
    torch_residential_gateway_map: str = (
        "US=nsstandard.x.proxiess.com:9000,"
        "CA=nsstandard.x.proxiess.com:9000,"
        "SG=nsstandardasia.x.proxiess.com:9002,"
        "IN=nsstandardasia.x.proxiess.com:9002,"
        "VN=nsstandardasia.x.proxiess.com:9002,"
        "MY=nsstandardasia.x.proxiess.com:9002,"
        "CN=nsstandardasia.x.proxiess.com:9002,"
        "DE=nsstandardeu.x.proxiess.com:9001,"
        "RU=nsstandardeu.x.proxiess.com:9001,"
        "FI=nsstandardeu.x.proxiess.com:9001"
    )
    # Standard dashboard exports IP:PORT:USER:PASS where geo is appended to PASS:
    # user:basepass-country-us. Legacy products can set this to "username".
    torch_residential_targeting_placement: str = "password"
    torch_host_isp: str = ""  # ISP gateway IP (from dashboard IP:PORT:USER:PASS)
    torch_port_isp: int = 0   # ISP gateway port
    # ISP proxies use a SEPARATE sub-user from residential. If your dashboard
    # gives you IP:PORT:USER:PASS, put USER and PASS here.
    # When blank, falls back to torch_username/torch_password.
    torch_isp_username: str = ""
    torch_isp_password: str = ""

    # --- Reseller management API (the control plane that mints/renews sub-users) ---
    # Master switch. OFF = use the static torch_username/torch_password above (today's
    # behaviour). ON = automatically provision + renew sub-users via the reseller API.
    torch_auto_provision: bool = False

    # Reseller API base hosts + product path segments.
    # Residential lives at e.g. https://premium.proxiesapi.xyz/proxy_api/v1/premium/...
    torch_reseller_base_residential: str = "https://standard.proxiesapi.xyz"  # TODO(torch): confirm API host
    torch_residential_product: str = "standard"  # TODO(torch): confirm API path for Standard
    # ISP lives at .../proxy_api/v1/tl-isps/...  (base host not in public docs)
    torch_reseller_base_isp: str = "https://isp.proxiesapi.xyz"  # TODO(torch): confirm ISP reseller host
    torch_isp_product_path: str = "tl-isps"

    # Residential provisioning knobs (data-balance based).
    # Kept small by default to protect limited credits — raise once you have headroom.
    torch_residential_alloc_gb: float = 0.5   # GB to allocate when creating a sub-user
    torch_residential_refill_gb: float = 0.5  # GB to add when topping up
    torch_residential_min_gb: float = 0.1     # refill when remaining drops below this

    # ISP provisioning knobs (time based).
    torch_isp_country: str = "US"             # US, AU, or EU
    torch_isp_product_name: str = ""          # TODO(torch): exact product name for the chosen country
    torch_isp_proxy_amount: int = 1           # TODO(torch): how many proxies per sub-user
    torch_isp_pay_terms: str = "monthly"      # monthly | quarterly | semi-annually | annually
    torch_isp_auth_type: str = "user"         # "user" or "socks"
    torch_isp_refresh_margin_days: int = 3    # extend when within this many days of expiry

    # --- Exit-IP capture (per-crawl proxy stats) ---
    # After each crawl, do a tiny best-effort request through the SAME proxy to an
    # IP-echo service and record the exit IP. ~1 KB per crawl. For sticky/ISP the IP
    # is exact (the session pins it); for rotating it's a representative pool IP.
    capture_exit_ip: bool = True
    exit_ip_echo_url: str = "https://api.ipify.org?format=json"
    exit_ip_timeout: float = 8.0

    # --- Scraper tiers ---
    # Lowest tier to start at: 1=curl_cffi, 2=Playwright, 3=Camoufox. Tier 1's
    # partial/blocked HTML produced inaccurate extraction (grabbed the wrong price),
    # so it's disabled by default. Set SCRAPER_MIN_TIER=1 to re-enable it — the
    # tier-1 code is kept intact, just unwired from the dispatch chain.
    scraper_min_tier: int = 2

    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-southeast-1"
    s3_evidence_bucket: str = "pricesync-evidence-dev"
    s3_frontend_bucket: str = "pricesync-dashboard-dev"

    secret_key: str = "changeme_32_chars_minimum_here"
    environment: str = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    # SEC-2: configurable CORS origins
    cors_origins: str = "http://localhost:5173"

    # Alert thresholds
    price_drop_threshold_pct: float = 5.0

    # --- LLM fallback extractor ---
    # Last resort in the extraction chain (bespoke → structured → regex → LLM).
    # Fires only when the deterministic chain returns no price, so cost/latency are
    # bounded to the long tail of sites without a bespoke/structured extractor.
    # Provider-agnostic: any OpenAI-compatible chat-completions endpoint works.
    #   OpenRouter : base=https://openrouter.ai/api/v1        model=tencent/hy3:free
    #   Gemini     : base=https://generativelanguage.googleapis.com/v1beta/openai
    #                model=gemini-2.5-flash   (key = Google AI Studio key, AIza...)
    llm_extractor_enabled: bool = False
    llm_extractor_base_url: str = "https://openrouter.ai/api/v1"
    llm_extractor_model: str = "tencent/hy3:free"
    openrouter_api_key: str = ""  # Bearer token for the OpenAI-compatible endpoint
    llm_extractor_max_chars: int = 18000   # visible-text budget sent to the model
    llm_extractor_max_tokens: int = 1500   # generous — reasoning models eat into this
    llm_extractor_timeout: float = 60.0
    # Thinking/reasoning control (extraction wants none — it's slow and unnecessary):
    #   OpenRouter reasoning models: set llm_extractor_disable_reasoning=true
    #     (sends {"reasoning":{"enabled":false}}), else they burn the whole token
    #     budget thinking and return empty content.
    #   Gemini (2.5/3.x Flash think by default): set llm_extractor_reasoning_effort=none
    #     (sends "reasoning_effort":"none") — cuts latency from ~90s to ~2s.
    llm_extractor_disable_reasoning: bool = False
    llm_extractor_reasoning_effort: str = ""  # "", "none", "low", "medium", "high"

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        if self.environment.lower() == "production":
            insecure = []
            if self.postgres_password == "changeme":
                insecure.append("POSTGRES_PASSWORD")
            if self.secret_key == "changeme_32_chars_minimum_here":
                insecure.append("SECRET_KEY")
            if insecure:
                raise ValueError(
                    f"Insecure default value(s) for {', '.join(insecure)} "
                    "cannot be used in production. Set them in .env or environment."
                )
        return self

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def async_database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
