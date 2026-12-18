"""Usage analytics for the dashboard overview."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from statistics import mean

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import ApiKey, Application, Document, Feedback, Investigation


def overview(db: Session) -> dict:
    now = datetime.now(timezone.utc)
    in_progress = ["queued", "validated", "classified", "retrieving", "analyzing", "planning", "verifying"]

    total_apps = db.query(func.count(Application.id)).scalar() or 0
    active_apps = db.query(func.count(Application.id)).filter(Application.status == "active").scalar() or 0
    total_inv = db.query(func.count(Investigation.id)).scalar() or 0
    completed = db.query(func.count(Investigation.id)).filter(Investigation.status == "completed").scalar() or 0
    failed = db.query(func.count(Investigation.id)).filter(Investigation.status == "failed").scalar() or 0
    in_prog = db.query(func.count(Investigation.id)).filter(Investigation.status.in_(in_progress)).scalar() or 0
    total_docs = db.query(func.count(Document.id)).scalar() or 0
    indexed_docs = db.query(func.count(Document.id)).filter(Document.status == "indexed").scalar() or 0
    active_keys = db.query(func.count(ApiKey.id)).filter(ApiKey.status == "active").scalar() or 0

    durations = [
        (i.completed_at - i.started_at).total_seconds()
        for i in db.query(Investigation).filter(
            Investigation.status == "completed",
            Investigation.started_at.isnot(None),
            Investigation.completed_at.isnot(None),
        ).all()
        if i.completed_at and i.started_at
    ]
    avg_resolution = round(mean(durations), 2) if durations else 0.0

    last7: list[dict] = []
    for day_offset in range(6, -1, -1):
        day_start = (now - timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        count = db.query(func.count(Investigation.id)).filter(
            Investigation.created_at >= day_start, Investigation.created_at < day_end
        ).scalar() or 0
        last7.append({"date": day_start.date().isoformat(), "count": count})

    categories: list[dict] = []
    rows = (
        db.query(Investigation.classification, func.count(Investigation.id))
        .filter(Investigation.classification.isnot(None))
        .group_by(Investigation.classification)
        .all()
    )
    counter: dict[str, int] = {}
    for classification, count in rows:
        cat = (classification or {}).get("category", "unknown")
        counter[cat] = counter.get(cat, 0) + int(count)
    categories = sorted(
        ({"category": k, "count": v} for k, v in counter.items()),
        key=lambda x: -x["count"],
    )[:6]

    return {
        "total_applications": total_apps,
        "active_applications": active_apps,
        "total_investigations": total_inv,
        "completed_investigations": completed,
        "failed_investigations": failed,
        "in_progress_investigations": in_prog,
        "avg_resolution_seconds": avg_resolution,
        "total_documents": total_docs,
        "indexed_documents": indexed_docs,
        "active_api_keys": active_keys,
        "demo_mode": settings.is_demo_mode,
        "investigations_last_7d": last7,
        "top_categories": categories,
    }
