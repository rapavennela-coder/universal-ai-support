"""Task runner: dispatches investigation/document work to Celery when a Redis
broker is reachable, otherwise executes inline on a worker thread (demo mode)."""
from __future__ import annotations

import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from os.path import basename
from urllib.parse import urlparse

from app.core.config import settings
from app.core.logging import get_logger
from app.db import SessionLocal

logger = get_logger(__name__)

_inline_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="uais-worker")
_broker_ok: bool | None = None


def _broker_reachable() -> bool:
    global _broker_ok
    if _broker_ok is not None:
        return _broker_ok
    try:
        parsed = urlparse(settings.redis_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 6379
        with socket.create_connection((host, port), timeout=0.5):
            _broker_ok = True
    except OSError:
        _broker_ok = False
        logger.warning("redis_unreachable_using_inline_runner")
    return _broker_ok


def _execute(investigation_id: str) -> None:
    """Open a fresh session (workers must not reuse request sessions)."""
    from app.orchestrator.orchestrator import run_investigation

    db = SessionLocal()
    try:
        run_investigation(db, investigation_id)
    finally:
        db.close()


def _execute_document(document_id: str, path: str) -> None:
    from app.services.document_service import process_document

    db = SessionLocal()
    try:
        with open(path, "rb") as f:
            content = f.read()
        filename = basename(path).split("_", 1)[-1]
        process_document(db, document_id, content, filename)
    finally:
        db.close()


def dispatch_investigation(investigation_id: str) -> str:
    """Queue an investigation. Returns 'celery' | 'inline'."""
    from app.workers.celery_app import CELERY_AVAILABLE, celery_app

    if CELERY_AVAILABLE and celery_app is not None and _broker_reachable():
        try:
            celery_app.send_task("uais.run_investigation", args=[investigation_id])
            logger.info("task_dispatched_celery", extra={"extra_fields": {"id": investigation_id}})
            return "celery"
        except Exception as exc:
            logger.warning("celery_dispatch_failed_falling_back", extra={"extra_fields": {"error": str(exc)}})

    thread = threading.Thread(target=_inline_pool.submit, args=(_execute, investigation_id), daemon=True)
    thread.start()
    logger.info("task_dispatched_inline", extra={"extra_fields": {"id": investigation_id}})
    return "inline"


def dispatch_document_processing(document_id: str, path: str) -> str:
    from app.workers.celery_app import CELERY_AVAILABLE, celery_app

    if CELERY_AVAILABLE and celery_app is not None and _broker_reachable():
        try:
            celery_app.send_task("uais.process_document", args=[document_id, path])
            return "celery"
        except Exception:
            pass
    thread = threading.Thread(target=_inline_pool.submit, args=(_execute_document, document_id, path), daemon=True)
    thread.start()
    return "inline"
