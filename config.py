from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_embed_model: str = "text-embedding-3-small"
    redis_url: str = "redis://localhost:6379/0"
    postgres_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/mindlink"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "mindlink_knowledge"
    log_level: str = "INFO"
    skill_exec_timeout: int = 30

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
