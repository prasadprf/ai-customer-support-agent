from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./support_agent.db"
    redis_url: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    jwt_secret: str = "change-me-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    cancel_cutoff_hours: int = 24
    max_tool_iterations: int = 5
    conversation_ttl_seconds: int = 3600
    seed_on_startup: bool = True
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60
    log_level: str = "INFO"

    @property
    def uses_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def llm_mode(self) -> str:
        return "openai" if self.openai_api_key else "fake"


@lru_cache
def get_settings() -> Settings:
    return Settings()
