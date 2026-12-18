"""Security primitives: password hashing, JWT tokens, API key generation/hashing.

Application API keys are generated once, shown once, and only a SHA-256 hash is
persisted. A keyed HMAC prefix makes hashes non-portable between deployments.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

API_KEY_PREFIX = "uais_"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return pwd_context.verify(password, password_hash)
    except Exception:
        return False


def create_access_token(subject: str, role: str, extra: dict[str, Any] | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def create_refresh_token(subject: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=settings.refresh_token_expire_days),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def generate_api_key() -> str:
    """Generate a new application API key (shown exactly once to the caller)."""
    return API_KEY_PREFIX + secrets.token_urlsafe(36)


def hash_api_key(api_key: str) -> str:
    """Keyed SHA-256 of the API key. Never store or log the raw key."""
    salt = settings.secret_key.encode("utf-8")
    return hmac.new(salt, api_key.encode("utf-8"), hashlib.sha256).hexdigest()


def redact_secrets(text: str) -> str:
    """Best-effort redaction of credentials before text reaches logs or an LLM."""
    import re

    if not text:
        return text
    patterns = [
        (r"(?i)\b(api[_-]?key|apikey|token|secret|password|passwd|pwd|authorization|bearer)\b\s*[:=]\s*\S+", r"\1=[REDACTED]"),
        (r"(?i)(sk-[A-Za-z0-9_\-]{16,})", "[REDACTED]"),
        (r"(?i)(uais_[A-Za-z0-9_\-]{16,})", "[REDACTED]"),
        (r"(?i)(Bearer\s+)\S+", r"\1[REDACTED]"),
        (r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----)[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----)", r"\1[REDACTED]\2"),
    ]
    out = text
    for pattern, repl in patterns:
        out = re.sub(pattern, repl, out)
    return out
