"""Mistral provider: Mistral's API is OpenAI-compatible, so we reuse that client."""
from __future__ import annotations

from app.ai.providers.openai_compatible import OpenAICompatibleProvider

MISTRAL_BASE_URL = "https://api.mistral.ai/v1"


class MistralProvider(OpenAICompatibleProvider):
    name = "mistral"

    def __init__(self, api_key: str, model: str, embed_model: str, **kwargs) -> None:
        super().__init__(
            api_key=api_key, model=model, embed_model=embed_model,
            base_url=MISTRAL_BASE_URL, **kwargs,
        )
