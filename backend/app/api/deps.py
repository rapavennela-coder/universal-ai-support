"""Shared FastAPI dependencies: auth, roles, pagination, app-key auth."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db import get_db
from app.models import Application, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

DB = Annotated[Session, Depends(get_db)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DB,
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    payload = decode_token(credentials.credentials)
    if payload is None or payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.query(User).filter(User.email == payload.get("sub")).first()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: UserRole):
    def checker(user: CurrentUser) -> User:
        allowed = {r.value for r in roles}
        if user.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires one of roles: {', '.join(sorted(allowed))}")
        return user

    return checker


def api_key_app(
    request: Request,
    db: DB,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> Application:
    """Authenticate an external application via its API key."""
    from app.services.api_key_service import authenticate_api_key
    from app.services.rate_limit import check_rate_limit

    app, error = authenticate_api_key(db, x_api_key or "")
    if app is None:
        status_code = status.HTTP_401_UNAUTHORIZED if error != "api_key_revoked" else status.HTTP_403_FORBIDDEN
        raise HTTPException(status_code, error.replace("_", " "))
    allowed, _remaining = check_rate_limit(app.id, app.rate_limit_rpm)
    if not allowed:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Rate limit exceeded")
    return app


ApiKeyApp = Annotated[Application, Depends(api_key_app)]


def auth_context(
    request: Request,
    db: DB,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> tuple[Application | None, User | None]:
    """Dual authentication: application API key takes precedence, else a
    dashboard JWT. Returns (application, user) with exactly one set."""
    from app.services.api_key_service import authenticate_api_key

    if x_api_key:
        app, error = authenticate_api_key(db, x_api_key)
        if app is None:
            status_code = status.HTTP_401_UNAUTHORIZED if error != "api_key_revoked" else status.HTTP_403_FORBIDDEN
            raise HTTPException(status_code, error.replace("_", " "))
        return app, None
    if credentials is not None:
        payload = decode_token(credentials.credentials)
        if payload is None or payload.get("type") != "access":
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
        user = db.query(User).filter(User.email == payload.get("sub")).first()
        if user is None or not user.is_active:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
        return None, user
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Provide X-API-Key or a bearer token")


AuthContext = Annotated[tuple[Application | None, User | None], Depends(auth_context)]


class Pagination:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size


PaginationParams = Annotated[Pagination, Depends(Pagination)]
