"""Vector stores. Tenant isolation is enforced at this layer: every query is
namespaced by application_id, so one application's documents are never
retrievable for another — regardless of similarity."""
from __future__ import annotations

import json
import os
import threading
from abc import ABC, abstractmethod

import numpy as np

from app.core.config import settings
from app.rag.chunker import Chunk


class VectorStore(ABC):
    @abstractmethod
    def add_chunks(self, application_id: str, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        ...

    @abstractmethod
    def query(self, application_id: str, embedding: list[float], top_k: int, filters: dict | None = None) -> list[dict]:
        """Returns [{text, score, page, filename, document_id, meta}]"""

    @abstractmethod
    def delete_document(self, application_id: str, document_id: str) -> int:
        ...

    @abstractmethod
    def delete_application(self, application_id: str) -> None:
        ...

    @abstractmethod
    def count(self, application_id: str) -> int:
        ...


class LocalVectorStore(VectorStore):
    """JSON-file-backed store with NumPy cosine similarity.

    Zero external services; suitable for a single node, demos and tests.
    Layout: {persist_dir}/{application_id}.json
    """

    def __init__(self, persist_dir: str | None = None) -> None:
        self.dir = persist_dir or os.path.join("data", "vectors")
        os.makedirs(self.dir, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, application_id: str) -> str:
        safe = "".join(c for c in application_id if c.isalnum() or c == "-")
        return os.path.join(self.dir, f"{safe}.json")

    def _load(self, application_id: str) -> list[dict]:
        path = self._path(application_id)
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save(self, application_id: str, records: list[dict]) -> None:
        with open(self._path(application_id), "w", encoding="utf-8") as f:
            json.dump(records, f)

    def add_chunks(self, application_id: str, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        records = self._load(application_id)
        for chunk, emb in zip(chunks, embeddings):
            records.append({
                "text": chunk.text,
                "embedding": emb,
                "application_id": application_id,
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "page": chunk.page,
                "meta": chunk.meta,
            })
        with self._lock:
            self._save(application_id, records)
        return len(chunks)

    def query(self, application_id: str, embedding: list[float], top_k: int, filters: dict | None = None) -> list[dict]:
        records = self._load(application_id)   # namespaced: isolation by construction
        if not records:
            return []
        matrix = np.array([r["embedding"] for r in records], dtype="float32")
        q = np.array(embedding, dtype="float32")
        q_norm = np.linalg.norm(q) or 1.0
        m_norm = np.linalg.norm(matrix, axis=1)
        m_norm[m_norm == 0] = 1.0
        scores = (matrix @ q) / (m_norm * q_norm)

        order = np.argsort(-scores)
        results: list[dict] = []
        seen_texts: set[str] = set()
        for i in order:
            if len(results) >= top_k:
                break
            r = records[int(i)]
            if filters:
                if any(r.get("meta", {}).get(k) != v for k, v in filters.items()):
                    continue
            key = r["text"][:120]
            if key in seen_texts:
                continue
            seen_texts.add(key)
            results.append({
                "text": r["text"],
                "score": float(scores[int(i)]),
                "application_id": application_id,
                "document_id": r["document_id"],
                "filename": r["filename"],
                "page": r["page"],
                "meta": r.get("meta", {}),
            })
        return results

    def delete_document(self, application_id: str, document_id: str) -> int:
        records = self._load(application_id)
        kept = [r for r in records if r["document_id"] != document_id]
        removed = len(records) - len(kept)
        with self._lock:
            self._save(application_id, kept)
        return removed

    def delete_application(self, application_id: str) -> None:
        path = self._path(application_id)
        if os.path.exists(path):
            os.remove(path)

    def count(self, application_id: str) -> int:
        return len(self._load(application_id))


class ChromaVectorStore(VectorStore):
    """ChromaDB-backed store (optional dependency, persistent)."""

    def __init__(self, persist_dir: str | None = None) -> None:
        import chromadb  # optional dep

        self.client = chromadb.PersistentClient(path=persist_dir or settings.chroma_persist_dir)
        self.prefix = settings.chroma_collection_prefix

    def _collection(self, application_id: str):
        return self.client.get_or_create_collection(f"{self.prefix}_{application_id}")

    def add_chunks(self, application_id: str, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        if not chunks:
            return 0
        col = self._collection(application_id)
        col.add(
            ids=[f"{c.document_id}:{c.index}" for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=embeddings,
            metadatas=[{
                "document_id": c.document_id, "filename": c.filename,
                "page": c.page, **{k: str(v) for k, v in c.meta.items()},
            } for c in chunks],
        )
        return len(chunks)

    def query(self, application_id: str, embedding: list[float], top_k: int, filters: dict | None = None) -> list[dict]:
        col = self._collection(application_id)
        res = col.query(query_embeddings=[embedding], n_results=top_k)
        out: list[dict] = []
        docs = res.get("documents") or [[]]
        metas = res.get("metadatas") or [[]]
        dists = res.get("distances") or [[]]
        for text, meta, dist in zip(docs[0], metas[0], dists[0]):
            out.append({
                "text": text,
                "score": 1.0 - float(dist),
                "application_id": application_id,
                "document_id": meta.get("document_id", ""),
                "filename": meta.get("filename", ""),
                "page": int(meta.get("page", 1)),
                "meta": meta,
            })
        return out

    def delete_document(self, application_id: str, document_id: str) -> int:
        col = self._collection(application_id)
        before = col.count()
        col.delete(where={"document_id": document_id})
        return before - col.count()

    def delete_application(self, application_id: str) -> None:
        try:
            self.client.delete_collection(f"{self.prefix}_{application_id}")
        except Exception:
            pass

    def count(self, application_id: str) -> int:
        return self._collection(application_id).count()


_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    global _store
    if _store is not None:
        return _store
    if settings.vector_store == "chroma":
        try:
            _store = ChromaVectorStore()
            return _store
        except ImportError:
            pass
    _store = LocalVectorStore()
    return _store
