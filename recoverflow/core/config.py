"""Environment-driven application configuration for RecoverFlow."""

from functools import lru_cache
from typing import List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed configuration loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "RecoverFlow"
    app_tagline: str = "Intelligent Payment Recovery & Reliability Platform"
    app_version: str = "0.2.0"
    app_env: str = Field(default="development", pattern="^(development|test|staging|production)$")
    debug: bool = False
    log_level: str = "INFO"

    # Database & Cache
    database_url: str = "sqlite+pysqlite:///./recoverflow_local.db"
    db_echo: bool = False
    redis_url: str = ""

    # API & Security
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    api_key: str = ""

    # Razorpay Test Mode (never live keys in dev/test)
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    # Operational safety flags
    enable_outbound_comms: bool = False
    synthetic_mode_label: str = "SYNTHETIC_AND_TESTBED"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.strip().upper()
        if upper not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return upper

    @field_validator("razorpay_key_id")
    @classmethod
    def validate_test_key_prefix(cls, v: str) -> str:
        if v and v.startswith("rzp_live_"):
            raise ValueError("Live Razorpay keys (rzp_live_) are blocked by default in RecoverFlow.")
        return v

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def razorpay_testbed_configured(self) -> bool:
        return bool(
            self.razorpay_key_id
            and self.razorpay_key_secret
            and self.razorpay_key_id.startswith("rzp_test_")
        )

    @property
    def database_dialect(self) -> str:
        return self.database_url.split(":", 1)[0].split("+", 1)[0]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

