"""Factory: pick the AI provider from settings, with honest fallback to mock."""
from __future__ import annotations

from app.ai.providers.base import AIProvider
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_provider: AIProvider | None = None


def get_ai_provider() -> AIProvider:
    global _provider
    if _provider is not None:
        return _provider

    common = {
        "timeout": settings.llm_timeout_seconds,
        "temperature": settings.llm_temperature,
        "max_tokens": settings.llm_max_output_tokens,
    }
    if settings.ai_provider == "mistral" and settings.mistral_api_key:
        from app.ai.providers.mistral import MistralProvider

        _provider = MistralProvider(
            api_key=settings.mistral_api_key,
            model=settings.mistral_model,
            embed_model=settings.mistral_embed_model,
            **common,
        )
    elif settings.ai_provider == "openai" and settings.openai_api_key:
        from app.ai.providers.openai_compatible import OpenAICompatibleProvider

        _provider = OpenAICompatibleProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            embed_model=settings.openai_embed_model,
            base_url=settings.openai_base_url or "https://api.openai.com/v1",
            **common,
        )
    elif settings.ai_provider == "gemini" and settings.gemini_api_key:
        from app.ai.providers.gemini import GeminiProvider

        _provider = GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            embed_model=settings.gemini_embed_model,
            timeout=settings.llm_timeout_seconds,
        )
    else:
        from app.ai.providers.mock import MockProvider

        _provider = MockProvider()
        logger.warning(
            "ai_provider_falling_back_to_mock",
            extra={"extra_fields": {
                "configured": settings.ai_provider,
                "reason": "no API key configured; results will be labelled MOCK",
            }},
        )
    return _provider


def reset_providers() -> None:
    """Used by tests to force re-reading settings."""
    global _provider
    _provider = None
    import app.embeddings as emb

    emb._embedder = None
