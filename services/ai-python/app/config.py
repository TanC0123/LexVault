"""Application configuration loaded from environment / repository .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repository root: services/ai-python/app/config.py -> parents[3]
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # PostgreSQL 17 — runtime service MUST connect strictly as `lexvault_app` (NOBYPASSRLS)
    postgres_host: str = Field(default="127.0.0.1", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_db: str = Field(default="lexvault", alias="POSTGRES_DB")
    postgres_app_user: str = Field(default="lexvault_app", alias="POSTGRES_APP_USER")
    postgres_app_password: str = Field(
        default="lexvault_app_dev_pwd", alias="POSTGRES_APP_PASSWORD"
    )
    pg_pool_min_size: int = Field(default=2, alias="PG_POOL_MIN_SIZE")
    pg_pool_max_size: int = Field(default=10, alias="PG_POOL_MAX_SIZE")

    # Redis 7 (mapped to 16379 in docker-compose to avoid local WSL redis-server conflicts)
    redis_host: str = Field(default="127.0.0.1", alias="REDIS_HOST")
    redis_port: int = Field(default=16379, alias="REDIS_PORT")
    redis_password: str = Field(default="lexvault_redis_dev_pwd", alias="REDIS_PASSWORD")
    outbox_stream_key: str = Field(default="lexvault:doc_events", alias="OUTBOX_STREAM_KEY")
    outbox_consumer_group: str = Field(
        default="lexvault_ingest_group", alias="OUTBOX_CONSUMER_GROUP"
    )
    outbox_consumer_name: str = Field(default="ai-worker-1", alias="OUTBOX_CONSUMER_NAME")
    worker_autostart: bool = Field(default=True, alias="AI_WORKER_AUTOSTART")
    worker_block_ms: int = Field(default=1500, alias="AI_WORKER_BLOCK_MS")

    # Shared JWT secret (identical to Java core-java HS256 signing key)
    jwt_secret: str = Field(
        default="lexvault_dev_jwt_secret_change_in_prod_min_32_chars",
        alias="JWT_SECRET",
    )

    # Shared local document storage directory (maps `local://...` URIs from Java upload)
    storage_dir: str = Field(default="./storage", alias="LEXVAULT_STORAGE_DIR")

    # Embedding provider: auto | local | openai_compatible | hash_semantic
    embedding_provider: Literal["auto", "local", "openai_compatible", "hash_semantic"] = Field(
        default="auto", alias="EMBEDDING_PROVIDER"
    )
    embedding_model: str = Field(default="BAAI/bge-m3", alias="EMBEDDING_MODEL")
    embedding_dim: int = Field(default=1024, alias="EMBEDDING_DIM")
    embedding_api_base: str = Field(default="", alias="EMBEDDING_API_BASE")
    embedding_api_key: str = Field(default="", alias="EMBEDDING_API_KEY")

    # LLM provider: openai_compatible | ollama | mock
    llm_provider: Literal["openai_compatible", "ollama", "mock"] = Field(
        default="openai_compatible", alias="LLM_PROVIDER"
    )
    llm_base_url: str = Field(default="https://api.deepseek.com/v1", alias="LLM_BASE_URL")
    llm_api_key: str = Field(default="replace_with_your_api_key", alias="LLM_API_KEY")
    llm_model: str = Field(default="deepseek-flash", alias="LLM_MODEL")
    llm_fallback_ollama_url: str = Field(
        default="http://127.0.0.1:11434/v1", alias="LLM_FALLBACK_OLLAMA_URL"
    )
    llm_fallback_ollama_model: str = Field(
        default="qwen2.5:7b", alias="LLM_FALLBACK_OLLAMA_MODEL"
    )
    llm_timeout_seconds: float = Field(default=45.0, alias="LLM_TIMEOUT_SECONDS")

    # Semantic cache
    semantic_cache_ttl_seconds: int = Field(default=1800, alias="SEMANTIC_CACHE_TTL_SECONDS")
    semantic_cache_threshold: float = Field(default=0.94, alias="SEMANTIC_CACHE_THRESHOLD")
    semantic_cache_max_recent: int = Field(default=64, alias="SEMANTIC_CACHE_MAX_RECENT")

    # Service port
    python_ai_port: int = Field(default=8000, alias="PYTHON_AI_PORT")

    @property
    def pg_conninfo(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} "
            f"dbname={self.postgres_db} user={self.postgres_app_user} "
            f"password={self.postgres_app_password}"
        )

    @property
    def resolved_storage_dir(self) -> Path:
        p = Path(self.storage_dir)
        if p.is_absolute():
            return p
        return (REPO_ROOT / p).resolve()

    @property
    def benchmarks_dir(self) -> Path:
        return (REPO_ROOT / "benchmarks").resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
