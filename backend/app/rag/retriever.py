"""RAG retrieval: embed the query, search the requesting application's
namespace only, apply metadata filters, rank and trim by minimum score."""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.core.security import redact_secrets
from app.embeddings import get_embedder
from app.rag.vector_store import get_vector_store


@dataclass
class RetrievedChunk:
    text: str
    score: float
    filename: str
    document_id: str
    page: int
    meta: dict


def retrieve(application_id: str, query: str, top_k: int | None = None, filters: dict | None = None) -> list[RetrievedChunk]:
    embedder = get_embedder()
    store = get_vector_store()
    k = top_k or settings.rag_top_k
    query_embedding = embedder.embed(redact_secrets(query)[:8000])
    raw = store.query(application_id, query_embedding, top_k=k, filters=filters)
    results = [
        RetrievedChunk(
            text=r["text"], score=r["score"], filename=r["filename"],
            document_id=r["document_id"], page=r["page"], meta=r.get("meta", {}),
        )
        for r in raw
        if r["score"] >= settings.rag_min_score
    ]
    results.sort(key=lambda c: -c.score)
    return results


def build_evidence(chunks: list[RetrievedChunk]) -> list[dict]:
    return [
        {
            "source": c.filename,
            "document_id": c.document_id,
            "page": c.page,
            "score": round(c.score, 4),
            "excerpt": c.text[:600],
        }
        for c in chunks
    ]
