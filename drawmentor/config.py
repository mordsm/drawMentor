from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = Field(default="sqlite:///./drawmentor.db", alias="DATABASE_URL")
    image_storage_path: Path = Field(default=Path("data/images"), alias="IMAGE_STORAGE_PATH")
    public_storage_base_url: str = Field(default="/images", alias="PUBLIC_STORAGE_BASE_URL")
    model_provider: str = Field(default="mock", alias="MODEL_PROVIDER")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")


@lru_cache
def get_settings() -> Settings:
    return Settings()
