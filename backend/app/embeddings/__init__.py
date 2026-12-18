"""Embedding backends.

- HashEmbedder: deterministic local feature-hashing embeddings. Zero network,
  zero dependencies; used for demo mode and the test suite. Clearly a fallback:
  semantic quality is much lower than a real embedding model.
- LocalEmbedder: sentence-transformers when the optional package is installed.
- ProviderEmbedder: delegates to the configured AI provider's embedding API.
"""
from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
EMBED_DIM = 384


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "")]


class Embedder(ABC):
    name: str = "base"
    dim: int = EMBED_DIM

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        ...


class HashEmbedder(Embedder):
    """Feature-hashing embedding with sublinear tf weighting and L2 norm.

    Deterministic and offline. Good enough to demonstrate retrieval, ranking
    and tenant isolation end-to-end; swap EMBEDDING_PROVIDER for production.
    """

    name = "hash"
    dim = EMBED_DIM

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _tokenize(text)
        if not tokens:
            return vec
        counts: dict[str, int] = {}
        for tok in tokens:
            counts[tok] = counts.get(tok, 0) + 1
        for tok, count in counts.items():
            weight = 1.0 + math.log(count)
            # three hashes per token: reduce collision impact
            for i in range(3):
                digest = hashlib.md5(f"{i}:{tok}".encode()).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign * weight
        # also add character 4-grams for robustness to typos/versions
        compact = " ".join(tokens)
        for i in range(max(0, len(compact) - 3)):
            gram = compact[i:i + 4]
            digest = hashlib.md5(gram.encode()).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dim
            vec[idx] += 0.35
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class LocalEmbedder(Embedder):
    """sentence-transformers embeddings (optional dependency, runs locally)."""

    name = "local"

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # optional dep

        self._model = SentenceTransformer(model_name)
        self.dim = int(self._model.get_sentence_embedding_dimension() or EMBED_DIM)

    def embed(self, text: str) -> list[float]:
        return [float(x) for x in self._model.encode(text[:8000])]


class ProviderEmbedder(Embedder):
    """Delegates to the configured cloud provider."""

    name = "provider"

    def __init__(self, provider) -> None:  # AIProvider
        self._provider = provider

    def embed(self, text: str) -> list[float]:
        return self._provider.generate_embedding(text)


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """Singleton embedder selected by settings. Falls back to HashEmbedder."""
    global _embedder
    if _embedder is not None:
        return _embedder
    from app.core.config import settings

    if settings.embedding_provider == "local":
        try:
            _embedder = LocalEmbedder(settings.local_embedding_model)
            return _embedder
        except ImportError:
            pass
    if settings.embedding_provider == "provider":
        try:
            from app.ai.factory import get_ai_provider

            _embedder = ProviderEmbedder(get_ai_provider())
            return _embedder
        except Exception:
            pass
    _embedder = HashEmbedder()
    return _embedder
