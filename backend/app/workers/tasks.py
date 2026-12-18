"""Celery task definitions (registered at worker import time)."""
from __future__ import annotations

from app.core.config import settings


def register_tasks() -> None:
    from app.workers.celery_app import celery_app

    @celery_app.task(
        name="uais.run_investigation",
        bind=True,
        max_retries=settings.investigation_max_retries,
        default_retry_delay=10,
        autoretry_for=(ConnectionError,),
    )
    def run_investigation_task(self, investigation_id: str) -> dict:  # noqa: ANN001
        from app.workers.runner import _execute

        _execute(investigation_id)
        return {"investigation_id": investigation_id, "status": "processed"}

    @celery_app.task(name="uais.process_document", bind=True, max_retries=1, default_retry_delay=10)
    def process_document_task(self, document_id: str, path: str) -> dict:  # noqa: ANN001
        from app.workers.runner import _execute_document

        _execute_document(document_id, path)
        return {"document_id": document_id, "status": "processed"}


register_tasks()
