"""All settings come from environment variables (or .env). Nothing secret lives in code."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./easoa.db"
    chroma_dir: str = "./chroma_db"
    secret_key: str = ""
    token_minutes: int = 480

    google_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"

    # "sentence-transformers" for real semantic search, "hashing" for offline/CI
    embedding_backend: str = "sentence-transformers"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    min_similarity: float = 0.30

    webhook_url: str = ""
    rate_limit_per_minute: int = 60
    health_check_seconds: int = 300
    max_upload_mb: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()
