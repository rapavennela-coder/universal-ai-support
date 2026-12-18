"""Chunking: split cleaned text into overlapping, size-bounded chunks.

Design (documented in docs/architecture.md):
- Size is measured in *words* as a token proxy (fast, dependency-free, close
  enough for retrieval; a real tokenizer can be swapped in).
- Splitting is structure-aware: paragraphs are kept together when they fit,
  sentences are the fallback unit, so technical context (error codes, steps,
  tables) is not shredded.
- Overlap re-includes the tail of the previous chunk so answers spanning a
  boundary remain retrievable.
- Every chunk carries document metadata (application_id, document_id,
  filename, page) so retrieval can filter per application and cite sources.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Chunk:
    text: str
    application_id: str
    document_id: str
    filename: str
    page: int
    index: int
    meta: dict = field(default_factory=dict)


def _split_words(text: str) -> list[str]:
    return text.split()


def chunk_pages(
    pages: list[dict],
    application_id: str,
    document_id: str,
    filename: str,
    chunk_size_words: int = 400,
    overlap_words: int = 50,
    extra_meta: dict | None = None,
) -> list[Chunk]:
    """Chunk page-aware text. chunk_size_words approximates ~512 tokens."""
    chunks: list[Chunk] = []
    idx = 0
    for page in pages:
        paragraphs = [p.strip() for p in page["text"].split("\n\n") if p.strip()]
        current: list[str] = []
        current_len = 0

        def flush() -> None:
            nonlocal current, current_len, idx
            if not current:
                return
            body = "\n\n".join(current)
            chunks.append(
                Chunk(
                    text=body,
                    application_id=application_id,
                    document_id=document_id,
                    filename=filename,
                    page=page.get("page", 1),
                    index=idx,
                    meta=dict(extra_meta or {}),
                )
            )
            idx += 1
            # carry overlap into the next chunk
            if overlap_words > 0:
                words = body.split()
                tail = words[-overlap_words:]
                current = [" ".join(tail)] if tail else []
                current_len = len(tail)
            else:
                current, current_len = [], 0

        for para in paragraphs:
            para_words = para.split()
            if len(para_words) > chunk_size_words:
                # long paragraph: split by sentence, then hard-split if needed
                sentences = _split_sentences(para)
                for sentence in sentences:
                    if current_len + len(sentence.split()) > chunk_size_words:
                        flush()
                    while len(sentence.split()) > chunk_size_words:
                        words = sentence.split()
                        current.append(" ".join(words[:chunk_size_words]))
                        current_len = chunk_size_words
                        flush()
                        sentence = " ".join(words[chunk_size_words - overlap_words:])
                    if sentence.strip():
                        current.append(sentence)
                        current_len += len(sentence.split())
            elif current_len + len(para_words) > chunk_size_words:
                flush()
                current.append(para)
                current_len = len(para_words)
            else:
                current.append(para)
                current_len += len(para_words)
        flush()
    return chunks


def _split_sentences(text: str) -> list[str]:
    import re

    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]
