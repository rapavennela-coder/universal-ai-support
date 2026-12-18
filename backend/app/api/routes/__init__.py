"""Route registry."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import analytics, applications, auth, knowledge, support

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(applications.router)
api_router.include_router(support.router)
api_router.include_router(knowledge.router)
api_router.include_router(analytics.router)
