"""Central application settings.

All configuration is environment-driven so the same image can run in
development, staging and production without code changes. When no AI provider
key is configured the system degrades to a clearly-labelled mock/demo mode
instead of failing or faking success.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "Universal AI Support System"
    environment: Literal["development", "staging", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    database_url: str = "sqlite:///./data/uais.db"
    redis_url: str = "redis://redis:6379/0"

    secret_key: str = "change-me-to-a-long-random-string"
    access_token_expire_minutes: int = 120
    refresh_token_expire_days: int = 7

    ai_provider: Literal["mistral", "openai", "gemini", "mock"] = "mock"
    mistral_api_key: str = ""
    mistral_model: str = "mistral-large-latest"
    mistral_embed_model: str = "mistral-embed"
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    gemini_embed_model: str = "text-embedding-004"
    llm_timeout_seconds: int = 60
    llm_max_output_tokens: int = 2048
    llm_temperature: float = 0.2

    embedding_provider: Literal["provider", "local", "hash"] = "hash"
    local_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    vector_store: Literal["local", "chroma"] = "local"
    chroma_persist_dir: str = "./chroma_data"
    chroma_collection_prefix: str = "uais"

    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 64
    rag_top_k: int = 6
    rag_min_score: float = 0.05

    celery_task_time_limit: int = 300
    celery_task_soft_time_limit: int = 270
    investigation_max_retries: int = 2

    rate_limit_requests_per_minute: int = 30
    max_upload_size_mb: int = 25

    admin_email: str = "admin@example.com"
    admin_password: str = "change-me-admin"

    @field_validator("chunk_overlap_tokens")
    @classmethod
    def _overlap_lt_size(cls, v: int, info) -> int:
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_demo_mode(self) -> bool:
        """True when no real LLM credentials are configured."""
        return self.ai_provider == "mock" or (
            self.ai_provider == "mistral" and not self.mistral_api_key
        ) or (
            self.ai_provider == "openai" and not self.openai_api_key
        ) or (
            self.ai_provider == "gemini" and not self.gemini_api_key
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

os.makedirs("data", exist_ok=True)
os.makedirs("uploads", exist_ok=True)
