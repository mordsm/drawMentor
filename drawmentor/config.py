from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "dev-insecure-change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(default="sqlite:///./drawmentor.db", alias="DATABASE_URL")
    image_storage_path: Path = Field(default=Path("data/images"), alias="IMAGE_STORAGE_PATH")
    public_storage_base_url: str = Field(default="/images", alias="PUBLIC_STORAGE_BASE_URL")
    model_provider: str = Field(default="mock", alias="MODEL_PROVIDER")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")

    # P0: Production security & TLS
    production_mode: bool = Field(default=False, alias="PRODUCTION_MODE")
    auth_mode: str = Field(default="disabled", alias="AUTH_MODE")  # "disabled" | "token"
    auth_secret_key: str = Field(default=INSECURE_DEFAULT_SECRET, alias="AUTH_SECRET_KEY")
    auth_token_ttl_seconds: int = Field(default=60 * 60 * 24 * 7, alias="AUTH_TOKEN_TTL_SECONDS")
    openai_tls_verify: bool = Field(default=True, alias="OPENAI_TLS_VERIFY")
    openai_ca_bundle: str | None = Field(default=None, alias="OPENAI_CA_BUNDLE")
    expose_public_images_mount: bool = Field(default=True, alias="EXPOSE_PUBLIC_IMAGES_MOUNT")

    # P0: Rate limiting & AI cost guardrails
    rate_limit_enabled: bool = Field(default=True, alias="RATE_LIMIT_ENABLED")
    rate_limit_requests_per_minute: int = Field(default=120, alias="RATE_LIMIT_REQUESTS_PER_MINUTE")
    rate_limit_ai_calls_per_minute: int = Field(default=20, alias="RATE_LIMIT_AI_CALLS_PER_MINUTE")
    daily_ai_budget_usd: float = Field(default=2.0, alias="DAILY_AI_BUDGET_USD")

    # P1/P2: Scaling & Server STT
    redis_url: str | None = Field(default=None, alias="REDIS_URL")
    stt_backend: str = Field(default="auto", alias="STT_BACKEND")  # "auto" | "openai" | "faster_whisper" | "disabled"
    openai_stt_model: str = Field(default="gpt-4o-mini-transcribe", alias="OPENAI_STT_MODEL")

    @property
    def effective_auth_mode(self) -> str:
        if self.production_mode:
            return "token"
        return "token" if self.auth_mode.strip().lower() == "token" else "disabled"

    @property
    def effective_tls_verify(self) -> bool | str:
        if self.openai_ca_bundle and Path(self.openai_ca_bundle).exists():
            return self.openai_ca_bundle
        return bool(self.openai_tls_verify)

    @property
    def effective_public_images_mount(self) -> bool:
        if self.production_mode:
            return False
        return bool(self.expose_public_images_mount)

    def validate_production_config(self) -> list[str]:
        issues: list[str] = []
        if self.production_mode:
            if self.auth_secret_key == INSECURE_DEFAULT_SECRET or len(self.auth_secret_key) < 24:
                issues.append("AUTH_SECRET_KEY must be a strong secret (>=24 chars) in PRODUCTION_MODE.")
            if not self.openai_tls_verify and not self.openai_ca_bundle:
                issues.append("OPENAI_TLS_VERIFY must not be disabled in PRODUCTION_MODE.")
        return issues


@lru_cache
def get_settings() -> Settings:
    return Settings()
