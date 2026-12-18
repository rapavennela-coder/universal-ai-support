"""Knowledge base: upload, list, get, delete documents (per application).

Authentication is dual-mode: an application API key (X-API-Key) scopes
operations to that application, or a dashboard JWT with ?application_id=."""
from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException, Request, UploadFile, status

from app.api.deps import AuthContext, DB, PaginationParams
from app.core.config import settings
from app.document_processing.extractors import SUPPORTED_EXTENSIONS, detect_doc_type
from app.models import Application, Document, UserRole
from app.schemas import DocumentOut, Paginated
from app.services import audit
from app.services.document_service import delete_document, save_upload
from app.workers.runner import dispatch_document_processing

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _resolve_application(db, ctx: AuthContext, application_id: str | None) -> Application:
    app, user = ctx
    if app is not None:
        return app
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    if not application_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "application_id query parameter required")
    target = db.query(Application).filter(Application.id == application_id).first()
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return target


@router.post("/upload", status_code=202)
async def upload_document(
    request: Request,
    db: DB,
    ctx: AuthContext,
    file: UploadFile,
    application_id: str | None = None,
) -> dict:
    app, user = ctx
    if user is not None and user.role == UserRole.VIEWER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Viewers cannot upload documents")
    target = _resolve_application(db, ctx, application_id)

    filename = os.path.basename(file.filename or "upload.txt")
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > settings.max_upload_size_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File too large")
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Empty file")

    doc = Document(
        application_id=target.id,
        filename=filename,
        doc_type=detect_doc_type(filename),
        size_bytes=len(content),
        status="pending",
        uploaded_by=user.id if user else None,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    path = save_upload(doc.id, filename, content)
    dispatch_document_processing(doc.id, path)

    audit.record(db, "document.uploaded", user_id=user.id if user else None,
                 application_id=target.id, detail={"document_id": doc.id, "filename": filename},
                 ip=request.client.host if request.client else "")

    return {
        "document_id": doc.id,
        "application_id": target.id,
        "filename": doc.filename,
        "status": doc.status,
        "message": "upload accepted; processing started",
    }


@router.get("/documents", response_model=Paginated)
def list_documents(
    db: DB,
    ctx: AuthContext,
    page: PaginationParams,
    application_id: str | None = None,
) -> Paginated:
    app, _user = ctx
    query = db.query(Document).order_by(Document.created_at.desc())
    if app is not None:
        query = query.filter(Document.application_id == app.id)
    elif application_id:
        query = query.filter(Document.application_id == application_id)
    total = query.count()
    items = query.offset(page.offset).limit(page.page_size).all()
    return Paginated(
        items=[DocumentOut.model_validate(d) for d in items],
        total=total, page=page.page, page_size=page.page_size,
        pages=(total + page.page_size - 1) // page.page_size,
    )


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: str, db: DB, ctx: AuthContext) -> DocumentOut:
    app, _user = ctx
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    if app is not None and doc.application_id != app.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Document belongs to another application")
    return DocumentOut.model_validate(doc)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document_route(document_id: str, db: DB, ctx: AuthContext) -> None:
    app, user = ctx
    if user is not None and user.role == UserRole.VIEWER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Viewers cannot delete documents")
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    if app is not None and doc.application_id != app.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Document belongs to another application")
    delete_document(db, document_id)
