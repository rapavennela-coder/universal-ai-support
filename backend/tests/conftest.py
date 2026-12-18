"""Shared pytest fixtures. Uses an isolated SQLite DB and the mock AI provider
so the whole suite runs offline."""
from __future__ import annotations

import os
import sys
import tempfile
import time

import pytest

_TMP = tempfile.mkdtemp(prefix="uais-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["AI_PROVIDER"] = "mock"
os.environ["EMBEDDING_PROVIDER"] = "hash"
os.environ["VECTOR_STORE"] = "local"
os.environ["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "1000"
os.environ["SECRET_KEY"] = "test-secret-key-for-ci-only"
os.environ["CHROMA_PERSIST_DIR"] = _TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _setup_db():
    init_db()
    yield


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def admin_token(client: TestClient) -> str:
    from app.core.config import settings

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture()
def auth_headers(admin_token: str) -> dict:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture()
def registered_app(client: TestClient, auth_headers: dict) -> dict:
    """A registered application with a raw API key."""
    resp = client.post(
        "/api/v1/applications",
        headers=auth_headers,
        json={
            "name": "Test E-commerce",
            "app_type": "ecommerce",
            "description": "Test storefront for payments",
            "environment": "production",
        },
    )
    assert resp.status_code == 201, resp.text
    app_data = resp.json()
    resp = client.post(
        f"/api/v1/applications/{app_data['id']}/api-keys",
        headers=auth_headers,
        params={"name": "ci"},
    )
    assert resp.status_code == 201, resp.text
    return {"application": app_data, "api_key": resp.json()["api_key"]}


def wait_for_investigation(client: TestClient, api_key: str, investigation_id: str, timeout: float = 20.0) -> dict:
    """Poll until the inline worker finishes or the timeout expires."""
    deadline = time.time() + timeout
    headers = {"X-API-Key": api_key}
    last = None
    while time.time() < deadline:
        resp = client.get(f"/api/v1/support/investigations/{investigation_id}", headers=headers)
        last = resp.json()
        if last["status"] in ("completed", "failed"):
            return last
        time.sleep(0.2)
    return last or {}
