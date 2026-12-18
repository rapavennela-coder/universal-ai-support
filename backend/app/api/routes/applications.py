"""Application registration + API key management."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import ApiKeyApp, CurrentUser, DB, PaginationParams, require_role
from app.models import ApiKey, Application, Investigation, UserRole
from app.schemas import (
    ApiKeyCreatedOut,
    ApiKeyOut,
    ApplicationCreate,
    ApplicationDetailOut,
    ApplicationOut,
    ApplicationUpdate,
    Paginated,
)
from app.services import audit
from app.services.api_key_service import create_api_key, revoke_api_key

router = APIRouter(prefix="/applications", tags=["applications"])


def _to_detail(db, app: Application) -> ApplicationDetailOut:
    out = ApplicationDetailOut.model_validate(app)
    out.document_count = len(app.documents)
    out.investigation_count = len(app.investigations)
    return out


@router.post("", response_model=ApplicationDetailOut, status_code=201)
def register_application(
    body: ApplicationCreate, request: Request, db: DB, user: CurrentUser
) -> ApplicationDetailOut:
    if user.role == UserRole.VIEWER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Viewers cannot register applications")
    app = Application(
        name=body.name,
        app_type=body.app_type,
        description=body.description,
        environment=body.environment,
        integration_details=body.integration_details,
        contact_email=body.contact_email,
        rate_limit_rpm=body.rate_limit_rpm,
        owner_id=user.id,
    )
    db.add(app)
    db.commit()
    db.refresh(app)
    audit.record(db, "application.registered", user_id=user.id, application_id=app.id,
                 detail={"name": app.name}, ip=request.client.host if request.client else "")
    return _to_detail(db, app)


@router.get("", response_model=Paginated)
def list_applications(db: DB, user: CurrentUser, page: PaginationParams) -> Paginated:
    query = db.query(Application).order_by(Application.created_at.desc())
    total = query.count()
    items = query.offset(page.offset).limit(page.page_size).all()
    return Paginated(
        items=[ApplicationOut.model_validate(a) for a in items],
        total=total, page=page.page, page_size=page.page_size,
        pages=(total + page.page_size - 1) // page.page_size,
    )


@router.get("/{app_id}", response_model=ApplicationDetailOut)
def get_application(app_id: str, db: DB, user: CurrentUser) -> ApplicationDetailOut:
    app = db.query(Application).filter(Application.id == app_id).first()
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return _to_detail(db, app)


@router.patch("/{app_id}", response_model=ApplicationDetailOut)
def update_application(
    app_id: str, body: ApplicationUpdate, db: DB, user: CurrentUser
) -> ApplicationDetailOut:
    if user.role == UserRole.VIEWER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Viewers cannot modify applications")
    app = db.query(Application).filter(Application.id == app_id).first()
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(app, field, value)
    db.commit()
    db.refresh(app)
    return _to_detail(db, app)


@router.post("/{app_id}/api-keys", response_model=ApiKeyCreatedOut, status_code=201)
def create_application_api_key(
    app_id: str, request: Request, db: DB, user: CurrentUser, name: str = "default"
) -> ApiKeyCreatedOut:
    if user.role not in (UserRole.ADMIN, UserRole.ANALYST):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Requires admin or analyst role")
    app = db.query(Application).filter(Application.id == app_id).first()
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    key, raw = create_api_key(db, app, name=name)
    audit.record(db, "api_key.created", user_id=user.id, application_id=app.id,
                 detail={"key_id": key.id}, ip=request.client.host if request.client else "")
    out = ApiKeyCreatedOut.model_validate(key)
    out.api_key = raw
    return out


@router.get("/{app_id}/api-keys", response_model=list[ApiKeyOut])
def list_api_keys(app_id: str, db: DB, user: CurrentUser) -> list[ApiKeyOut]:
    app = db.query(Application).filter(Application.id == app_id).first()
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return [ApiKeyOut.model_validate(k) for k in app.api_keys]


@router.delete("/{app_id}/api-keys/{key_id}", status_code=204)
def revoke_application_api_key(app_id: str, key_id: str, db: DB, user: CurrentUser) -> None:
    if user.role not in (UserRole.ADMIN, UserRole.ANALYST):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Requires admin or analyst role")
    key = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.application_id == app_id).first()
    if key is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "API key not found")
    revoke_api_key(db, key)
    audit.record(db, "api_key.revoked", user_id=user.id, application_id=app_id, detail={"key_id": key.id})


@router.delete("/{app_id}", status_code=204)
def delete_application(app_id: str, db: DB, user: CurrentUser) -> None:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Requires admin role")
    app = db.query(Application).filter(Application.id == app_id).first()
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    from app.rag.vector_store import get_vector_store

    get_vector_store().delete_application(app.id)
    db.delete(app)
    db.commit()
