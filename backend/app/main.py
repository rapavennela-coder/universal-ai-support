"""FastAPI application entrypoint.

Run:  uvicorn app.main:app --reload   (from backend/)
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.core.security import redact_secrets
from app.db import init_db

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info(
        "startup",
        extra={"extra_fields": {
            "environment": settings.environment,
            "ai_provider": settings.ai_provider,
            "demo_mode": settings.is_demo_mode,
        }},
    )
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Universal AI-powered technical support engine. Integrated applications "
        "submit problems through a common REST API with per-application API keys; "
        "a multi-agent AI pipeline investigates, retrieves grounded evidence and "
        "produces an actionable resolution plan."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    import uuid

    rid = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    request_id_ctx.set(rid)
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


@app.middleware("http")
async def redact_response_errors(request: Request, call_next):
    response = await call_next(request)
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "unhandled_exception",
        extra={"extra_fields": {"path": request.url.path, "error": redact_secrets(str(exc))[:500]}},
    )
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["health"])
def health() -> dict:
    return {
        "status": "ok",
        "environment": settings.environment,
        "demo_mode": settings.is_demo_mode,
        "version": "1.0.0",
    }
