"""Universal support API: submit problems, poll investigation status/results.

External applications authenticate with X-API-Key; dashboard users may read
any investigation for which they know the id."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import ApiKeyApp, CurrentUser, DB, PaginationParams
from app.core.config import settings
from app.core.security import redact_secrets
from app.models import Application, Investigation
from app.orchestrator.orchestrator import STAGES
from app.schemas import (
    InvestigateRequest,
    InvestigationDetailOut,
    InvestigationOut,
    InvestigationResult,
    Paginated,
)
from app.services import audit
from app.workers.runner import dispatch_investigation

router = APIRouter(prefix="/support", tags=["support"])


@router.post("/investigate", status_code=202)
def submit_investigation(
    body: InvestigateRequest, request: Request, db: DB, app: ApiKeyApp
) -> dict:
    """Accept a support request from an integrated application."""
    request_id = body.request_id or str(uuid.uuid4())

    existing = db.query(Investigation).filter(Investigation.request_id == request_id).first()
    if existing is not None:
        if existing.application_id != app.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "request_id already used by another application")
        return {
            "investigation_id": existing.id,
            "request_id": existing.request_id,
            "status": existing.status,
            "idempotent_replay": True,
            "stages": STAGES,
            "mode": "mock" if settings.is_demo_mode else "live",
        }

    inv = Investigation(
        request_id=request_id,
        application_id=app.id,
        problem_summary=redact_secrets(body.problem.strip()),
        error_message=redact_secrets(body.error_message or "")[:8000],
        stack_trace=redact_secrets(body.stack_trace or "")[:20000],
        app_logs=redact_secrets(body.logs or "")[:50000],
        environment_info=body.environment_info,
        metadata_json=body.metadata,
        priority=body.priority,
        status="queued",
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)

    audit.record(db, "investigation.submitted", application_id=app.id,
                 detail={"investigation_id": inv.id, "priority": body.priority},
                 ip=request.client.host if request.client else "")

    dispatch_investigation(inv.id)

    return {
        "investigation_id": inv.id,
        "request_id": inv.request_id,
        "status": inv.status,
        "stages": STAGES,
        "mode": "mock" if settings.is_demo_mode else "live",
    }


def _get_scoped(db, investigation_id: str, app: Application | None) -> Investigation:
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if inv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    if app is not None and inv.application_id != app.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Investigation belongs to another application")
    return inv


@router.get("/investigations", response_model=Paginated)
def list_investigations(db: DB, app: ApiKeyApp, page: PaginationParams) -> Paginated:
    query = (
        db.query(Investigation)
        .filter(Investigation.application_id == app.id)
        .order_by(Investigation.created_at.desc())
    )
    total = query.count()
    items = query.offset(page.offset).limit(page.page_size).all()
    return Paginated(
        items=[InvestigationOut.model_validate(i) for i in items],
        total=total, page=page.page, page_size=page.page_size,
        pages=(total + page.page_size - 1) // page.page_size,
    )


@router.get("/investigations/{investigation_id}", response_model=InvestigationDetailOut)
def get_investigation(investigation_id: str, db: DB, app: ApiKeyApp) -> InvestigationDetailOut:
    return InvestigationDetailOut.model_validate(_get_scoped(db, investigation_id, app))


@router.get("/investigations/{investigation_id}/result", response_model=InvestigationResult)
def get_result(investigation_id: str, db: DB, app: ApiKeyApp) -> InvestigationResult:
    inv = _get_scoped(db, investigation_id, app)
    if inv.status != "completed":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Result not ready: investigation status is '{inv.status}'",
        )
    return InvestigationResult.model_validate(inv.result or {})
