"""Database engine, session factory and declarative base.

PostgreSQL is the production target (see docker-compose.yml); SQLite keeps
local development and the test suite dependency-free.
"""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def _make_engine():
    url = settings.database_url
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = 10
        kwargs["max_overflow"] = 20
    return create_engine(url, **kwargs)


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables and seed the initial admin user."""
    import app.models  # noqa: F401  (register models)

    Base.metadata.create_all(bind=engine)
    _seed_admin()


def _seed_admin() -> None:
    from app.core.security import hash_password
    from app.models import User, UserRole

    with SessionLocal() as db:
        if db.query(User).filter(User.role == UserRole.ADMIN).first() is None:
            db.add(
                User(
                    email=settings.admin_email,
                    password_hash=hash_password(settings.admin_password),
                    role=UserRole.ADMIN,
                    is_active=True,
                )
            )
            db.commit()
