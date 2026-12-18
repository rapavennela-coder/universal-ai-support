"""Celery application. When Redis is unreachable the API falls back to an
in-process threaded runner (see workers/runner.py) so the system stays
runnable without extra infrastructure."""
from __future__ import annotations

from app.core.config import settings

try:
    from celery import Celery

    celery_app = Celery(
        "uais",
        broker=settings.redis_url,
        backend=settings.redis_url,
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_time_limit=settings.celery_task_time_limit,
        task_soft_time_limit=settings.celery_task_soft_time_limit,
        task_acks_late=True,
        worker_max_tasks_per_child=100,
        task_track_started=True,
        broker_connection_retry_on_startup=True,
    )
    CELERY_AVAILABLE = True
except ImportError:       # celery not installed
    celery_app = None
    CELERY_AVAILABLE = False
