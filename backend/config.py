from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini", "mock": "mock"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent / ".env", extra="ignore"
    )

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/event_manager"

    llm_provider: str = "gemini"  # gemini | openai | mock
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_temperature: float = 0.4
    llm_timeout_seconds: float = 90.0

    max_revisions: int = Field(2, ge=0, le=2)  # hard cap: never more than 2 revision cycles
    approval_score: int = Field(80, ge=0, le=100)
    max_concurrent_pipelines: int = Field(3, ge=1, le=20)

    cors_origins: str = "http://localhost:5173"

    @property
    def effective_provider(self) -> str:
        provider = self.llm_provider.strip().lower()
        if provider not in DEFAULT_MODELS:
            raise ValueError(f"LLM_PROVIDER must be one of {list(DEFAULT_MODELS)}, got '{provider}'")
        # No key -> run the offline demo agents instead of failing on every request.
        return provider if (self.llm_api_key or provider == "mock") else "mock"

    @property
    def effective_model(self) -> str:
        provider = self.effective_provider
        return self.llm_model.strip() or DEFAULT_MODELS[provider]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
