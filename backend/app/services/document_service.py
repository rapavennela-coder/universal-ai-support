"""Document ingestion pipeline: validate → extract → clean → chunk → embed →
store → index. Runs synchronously when called inline, or inside a Celery task."""
from __future__ import annotations

import os

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db import SessionLocal
from app.document_processing import cleaner, extractors
from app.embeddings import get_embedder
from app.models import Document
from app.rag.chunker import chunk_pages
from app.rag.vector_store import get_vector_store

logger = get_logger(__name__)

UPLOAD_DIR = os.path.join("data", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def save_upload(document_id: str, filename: str, content: bytes) -> str:
    safe_name = f"{document_id}_{os.path.basename(filename)}"[:200]
    path = os.path.join(UPLOAD_DIR, safe_name)
    with open(path, "wb") as f:
        f.write(content)
    return path


def process_document(db: Session, document_id: str, content: bytes, filename: str) -> bool:
    """Full ingestion pipeline for one uploaded document. Returns success."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        return False
    try:
        doc.status = "processing"
        db.commit()

        extracted = extractors.extract(filename, content)
        if not extracted.ok:
            if extracted.meta.get("needs_ocr"):
                doc.status = "failed"
                doc.error = (
                    "PDF appears to be scanned (no extractable text). OCR is not "
                    "enabled in this deployment; upload a text-based PDF."
                )
            else:
                doc.status = "failed"
                doc.error = "no text could be extracted from the file"
            db.commit()
            return False

        pages = cleaner.clean_pages(extracted.pages)
        chunks = chunk_pages(
            pages,
            application_id=doc.application_id,
            document_id=doc.id,
            filename=doc.filename,
            chunk_size_words=max(64, settings.chunk_size_tokens * 3 // 4),
            overlap_words=max(0, settings.chunk_overlap_tokens * 3 // 4),
            extra_meta={"doc_type": doc.doc_type},
        )
        if not chunks:
            doc.status = "failed"
            doc.error = "document produced no chunks"
            db.commit()
            return False

        embedder = get_embedder()
        embeddings = [embedder.embed(c.text[:8000]) for c in chunks]
        store = get_vector_store()
        stored = store.add_chunks(doc.application_id, chunks, embeddings)

        doc.status = "indexed"
        doc.chunk_count = stored
        doc.error = ""
        doc.meta_info = {**extracted.meta, "chunks": stored, "embedding": embedder.name}
        db.commit()
        logger.info("document_indexed", extra={"extra_fields": {"id": doc.id, "chunks": stored}})
        return True

    except Exception as exc:
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc is not None:
            doc.status = "failed"
            doc.error = f"{exc.__class__.__name__}: {exc}"
            db.commit()
        logger.error("document_processing_failed", extra={"extra_fields": {"id": document_id, "error": str(exc)}})
        return False


def delete_document(db: Session, document_id: str) -> bool:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        return False
    get_vector_store().delete_document(doc.application_id, doc.id)
    db.delete(doc)
    db.commit()
    return True
