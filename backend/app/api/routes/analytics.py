"""Dashboard analytics + feedback + admin listing of all investigations."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import AuthContext, CurrentUser, DB, PaginationParams
from app.models import Application, Feedback, Investigation, UserRole
from app.schemas import (
    FeedbackCreate,
    FeedbackOut,
    InvestigationOut,
    OverviewOut,
    Paginated,
)
from app.services.analytics_service import overview

router = APIRouter(tags=["analytics"])

_ADMIN_ROLES = (UserRole.ADMIN, UserRole.ANALYST)


@router.get("/analytics/overview", response_model=OverviewOut)
def analytics_overview(db: DB, user: CurrentUser) -> OverviewOut:
    return OverviewOut(**overview(db))


@router.get("/investigations", response_model=Paginated)
def list_all_investigations(
    db: DB, user: CurrentUser, page: PaginationParams,
    application_id: str | None = None, status_filter: str | None = None,
) -> Paginated:
    query = db.query(Investigation).order_by(Investigation.created_at.desc())
    if application_id:
        query = query.filter(Investigation.application_id == application_id)
    if status_filter:
        query = query.filter(Investigation.status == status_filter)
    total = query.count()
    items = query.offset(page.offset).limit(page.page_size).all()
    return Paginated(
        items=[InvestigationOut.model_validate(i) for i in items],
        total=total, page=page.page, page_size=page.page_size,
        pages=(total + page.page_size - 1) // page.page_size,
    )


@router.get("/investigations/{investigation_id}", response_model=InvestigationOut)
def dashboard_get_investigation(investigation_id: str, db: DB, user: CurrentUser) -> InvestigationOut:
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if inv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return InvestigationOut.model_validate(inv)


@router.post("/feedback", response_model=FeedbackOut, status_code=201)
def submit_feedback(body: FeedbackCreate, db: DB, ctx: AuthContext) -> FeedbackOut:
    """Feedback on an investigation, from the application (API key) or a
    dashboard user."""
    app, user = ctx
    inv = db.query(Investigation).filter(Investigation.id == body.investigation_id).first()
    if inv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    if app is not None and inv.application_id != app.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Investigation belongs to another application")
    fb = Feedback(
        investigation_id=inv.id,
        application_id=inv.application_id,
        rating=body.rating,
        resolution_worked=body.resolution_worked,
        comment=body.comment,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return FeedbackOut.model_validate(fb)


@router.get("/feedback", response_model=Paginated)
def list_feedback(db: DB, user: CurrentUser, page: PaginationParams) -> Paginated:
    query = db.query(Feedback).order_by(Feedback.created_at.desc())
    total = query.count()
    items = query.offset(page.offset).limit(page.page_size).all()
    return Paginated(
        items=[FeedbackOut.model_validate(f) for f in items],
        total=total, page=page.page, page_size=page.page_size,
        pages=(total + page.page_size - 1) // page.page_size,
    )
