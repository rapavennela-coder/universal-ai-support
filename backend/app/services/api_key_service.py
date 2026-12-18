"""API key lifecycle and authentication."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.security import API_KEY_PREFIX, generate_api_key, hash_api_key
from app.core.logging import get_logger
from app.models import ApiKey, Application

logger = get_logger(__name__)


def create_api_key(db: Session, application: Application, name: str = "default", expires_at=None) -> tuple[ApiKey, str]:
    """Create a key. The raw key is returned exactly once and never stored."""
    raw = generate_api_key()
    key = ApiKey(
        application_id=application.id,
        name=name,
        key_hash=hash_api_key(raw),
        key_prefix=raw[:12] + "…",
        status="active",
        expires_at=expires_at,
    )
    db.add(key)
    db.commit()
    db.refresh(key)
    logger.info("api_key_created", extra={"extra_fields": {"application_id": application.id, "key_id": key.id}})
    return key, raw


def revoke_api_key(db: Session, key: ApiKey) -> ApiKey:
    key.status = "revoked"
    db.commit()
    return key


def authenticate_api_key(db: Session, api_key: str) -> tuple[Application | None, str]:
    """Validate a presented key. Returns (application, error_code)."""
    if not api_key or not api_key.startswith(API_KEY_PREFIX):
        return None, "invalid_api_key"
    key = db.query(ApiKey).filter(ApiKey.key_hash == hash_api_key(api_key)).first()
    if key is None:
        return None, "invalid_api_key"
    if key.status != "active":
        return None, "api_key_revoked"
    if key.expires_at is not None:
        expires = key.expires_at if key.expires_at.tzinfo else key.expires_at.replace(tzinfo=timezone.utc)
        if expires < datetime.now(timezone.utc):
            return None, "api_key_expired"
    app = db.query(Application).filter(Application.id == key.application_id).first()
    if app is None or app.status != "active":
        return None, "application_inactive"
    key.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return app, ""
