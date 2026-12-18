"""Pydantic request/response schemas for the whole API."""
from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- auth
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str
    email: str


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(ORMModel):
    id: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


# ---------------------------------------------------------------- applications
class ApplicationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    app_type: Literal[
        "ecommerce", "healthcare", "banking", "education", "saas",
        "inventory", "crm", "hr", "project_management", "other",
    ]
    description: str = Field(default="", max_length=4000)
    environment: Literal["production", "staging", "development", "qa"] = "production"
    integration_details: dict[str, Any] = Field(default_factory=dict)
    contact_email: str = ""
    rate_limit_rpm: int = Field(default=30, ge=1, le=1000)


class ApplicationUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    environment: str | None = None
    integration_details: dict[str, Any] | None = None
    contact_email: str | None = None
    status: Literal["active", "paused", "disabled"] | None = None
    rate_limit_rpm: int | None = Field(default=None, ge=1, le=1000)


class ApiKeyOut(ORMModel):
    id: str
    name: str
    key_prefix: str
    status: str
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


class ApiKeyCreatedOut(ApiKeyOut):
    """Returned once, at creation time only, and includes the raw key."""
    api_key: str = ""


class ApplicationOut(ORMModel):
    id: str
    name: str
    app_type: str
    description: str
    environment: str
    integration_details: dict[str, Any]
    contact_email: str
    status: str
    rate_limit_rpm: int
    created_at: datetime


class ApplicationDetailOut(ApplicationOut):
    api_keys: list[ApiKeyOut]
    document_count: int = 0
    investigation_count: int = 0


# ---------------------------------------------------------------- support
class InvestigateRequest(BaseModel):
    problem: str = Field(min_length=10, max_length=8000, description="Description of the problem")
    error_message: str = Field(default="", max_length=8000)
    stack_trace: str = Field(default="", max_length=20000)
    logs: str = Field(default="", max_length=50000)
    environment_info: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    priority: Literal["low", "normal", "high", "critical"] = "normal"
    request_id: str | None = Field(default=None, max_length=64, description="Client idempotency key")

    @field_validator("problem")
    @classmethod
    def _nonblank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("problem must not be blank")
        return v


class PipelineStep(ORMModel):
    stage: str
    status: Literal["pending", "running", "done", "failed", "skipped"]
    detail: str = ""
    ts: datetime | None = None


class EvidenceOut(ORMModel):
    source: str
    document_id: str | None = None
    page: int | None = None
    score: float = 0.0
    excerpt: str = ""


class InvestigationResult(ORMModel):
    problem_summary: str = ""
    symptoms: list[str] = []
    root_cause: str = ""
    root_cause_confidence: float = 0.0
    facts: list[str] = []                 # verified from evidence/logs
    hypotheses: list[str] = []            # unverified assumptions
    evidence: list[EvidenceOut] = []
    investigation_steps: list[str] = []
    recommended_solution: str = ""
    solution_steps: list[str] = []
    verification_steps: list[str] = []
    prevention: list[str] = []
    missing_information: list[str] = []
    confidence: float = 0.0
    mode: Literal["live", "mock"] = "mock"
    model_used: str = ""
    requires_authorization: bool = False
    authorized_actions: list[str] = []


class InvestigationOut(ORMModel):
    id: str
    request_id: str
    application_id: str
    status: str
    stage: int
    priority: str
    problem_summary: str
    confidence: float
    steps: list[dict[str, Any]]
    error: str
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class InvestigationDetailOut(InvestigationOut):
    error_message: str
    stack_trace: str
    environment_info: dict[str, Any]
    classification: dict[str, Any]
    result: InvestigationResult | None = None


# ---------------------------------------------------------------- knowledge
class DocumentOut(ORMModel):
    id: str
    application_id: str
    filename: str
    doc_type: str
    size_bytes: int
    status: str
    error: str
    chunk_count: int
    meta_info: dict[str, Any]
    created_at: datetime


class Paginated(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
    pages: int


# ---------------------------------------------------------------- analytics
class OverviewOut(BaseModel):
    total_applications: int
    active_applications: int
    total_investigations: int
    completed_investigations: int
    failed_investigations: int
    in_progress_investigations: int
    avg_resolution_seconds: float
    total_documents: int
    indexed_documents: int
    active_api_keys: int
    demo_mode: bool
    investigations_last_7d: list[dict[str, Any]]
    top_categories: list[dict[str, Any]]


class AgentRunOut(ORMModel):
    agent: str
    status: str
    detail: str
    ts: datetime | None = None


# ---------------------------------------------------------------- feedback
class FeedbackCreate(BaseModel):
    investigation_id: str = Field(min_length=1, max_length=64)
    rating: int = Field(ge=1, le=5)
    resolution_worked: bool | None = None
    comment: str = Field(default="", max_length=4000)


class FeedbackOut(ORMModel):
    id: str
    investigation_id: str
    application_id: str
    rating: int
    resolution_worked: bool | None
    comment: str
    created_at: datetime
