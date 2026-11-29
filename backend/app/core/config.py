from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Enterprise AI Operations Platform"
    app_version: str = "0.1.0"
    app_env: str = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    backend_cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    database_url: str = (
        "postgresql+psycopg://enterprise_ai:enterprise_ai@localhost:5432/enterprise_ai"
    )
    redis_url: str = "redis://localhost:6379/0"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = 768
    tavily_api_key: str | None = None
    rag_embedding_provider: str = "local"
    dataset_root: Path = Path("../datasets")
    rag_index_path: Path = Path("data/index")
    openai_api_key: str | None = None
    ai_provider: str = "gemini"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-5-mini"
    api_key: str | None = None
    rate_limit_per_minute: int = 60
    communication_mode: str = "mock"
    gmail_access_token: str | None = None
    gmail_sender: str = "me"
    slack_bot_token: str | None = None
    whatsapp_access_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    langsmith_api_key: str | None = None
    langsmith_tracing: bool = False
    langsmith_project: str = "enterprise-ai-capstone"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("backend_cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
