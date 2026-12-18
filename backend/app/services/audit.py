"""Audit trail helper."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session,
    action: str,
    user_id: str | None = None,
    application_id: str | None = None,
    detail: dict | None = None,
    ip: str = "",
) -> None:
    db.add(AuditLog(
        user_id=user_id,
        application_id=application_id,
        action=action,
        detail=detail or {},
        ip=ip or "",
    ))
    db.commit()
