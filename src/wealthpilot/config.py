"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "WealthPilot AI"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./data/wealthpilot.db"

    default_seed: int = 42
    num_clients: int = 50
    simulation_months: int = 24

    max_single_trade_pct: float = 0.25
    transaction_cost_bps: float = 10.0

    llm_provider: str = "deterministic"
    openai_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    cors_origins: str = (
        "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,"
        "https://wealth-pilot-ai-six.vercel.app"
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
