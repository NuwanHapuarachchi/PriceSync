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

    torch_username: str = ""
    torch_password: str = ""
    torch_api_key: str = ""
    torch_host_residential: str = "resi.torchlabs.xyz"
    torch_port_residential: int = 8888
    torch_host_isp: str = "isp.torchlabs.xyz"
    torch_port_isp: int = 9999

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
