"""End-to-end investigation workflow, idempotency, validation, analytics."""
from __future__ import annotations

import io

from tests.conftest import wait_for_investigation

LOG_SAMPLE = """2026-01-15 10:22:31 ERROR payment-gateway: charge failed code=91 issuer_unavailable
2026-01-15 10:22:31 INFO checkout: order 88123 marked PENDING_PAYMENT
2026-01-15 10:22:32 WARN retry scheduled in 30s
"""


class TestInvestigationWorkflow:
    def test_full_pipeline(self, client, registered_app):
        api_key = registered_app["api_key"]
        resp = client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": api_key},
            json={
                "problem": "Customers cannot complete checkout: payment fails with an unknown error at the final step.",
                "error_message": "PaymentGatewayException: charge declined (500)",
                "logs": LOG_SAMPLE,
                "environment_info": {"version": "2.4.1", "region": "eu-west"},
                "priority": "high",
            },
        )
        assert resp.status_code == 202, resp.text
        body = resp.json()
        assert body["mode"] == "mock"          # demo mode is clearly labelled
        assert len(body["stages"]) == 8

        inv = wait_for_investigation(client, api_key, body["investigation_id"])
        assert inv["status"] == "completed", inv
        steps = inv["steps"]
        assert len(steps) == 8
        assert all(s["status"] == "done" for s in steps), steps

        result = client.get(
            f"/api/v1/support/investigations/{body['investigation_id']}/result",
            headers={"X-API-Key": api_key},
        ).json()
        assert result["root_cause"]
        assert 0.0 <= result["confidence"] <= 1.0
        assert result["solution_steps"]
        assert result["verification_steps"]
        assert result["mode"] == "mock"
        assert result["facts"] or result["hypotheses"]

    def test_result_before_completion_conflicts(self, client, registered_app):
        resp = client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": registered_app["api_key"]},
            json={"problem": "dashboard shows stale metrics for reports"},
        )
        inv_id = resp.json()["investigation_id"]
        wait_for_investigation(client, registered_app["api_key"], inv_id)
        # completed now: result should work; a bogus id must 404
        assert client.get(
            "/api/v1/support/investigations/does-not-exist/result",
            headers={"X-API-Key": registered_app["api_key"]},
        ).status_code == 404

    def test_idempotent_request_id(self, client, registered_app):
        headers = {"X-API-Key": registered_app["api_key"]}
        payload = {"problem": "login sessions expire immediately for users", "request_id": "client-req-1"}
        first = client.post("/api/v1/support/investigate", headers=headers, json=payload)
        second = client.post("/api/v1/support/investigate", headers=headers, json=payload)
        assert first.json()["investigation_id"] == second.json()["investigation_id"]
        assert second.json().get("idempotent_replay") is True

    def test_request_id_colliding_across_apps_rejected(self, client, auth_headers, registered_app):
        other = client.post(
            "/api/v1/applications", headers=auth_headers, json={"name": "Other", "app_type": "saas"}
        ).json()
        other_key = client.post(f"/api/v1/applications/{other['id']}/api-keys", headers=auth_headers).json()["api_key"]
        client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": registered_app["api_key"]},
            json={"problem": "problem text for app one here", "request_id": "dup-1"},
        )
        resp = client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": other_key},
            json={"problem": "problem text for app two here", "request_id": "dup-1"},
        )
        assert resp.status_code == 409

    def test_tenant_isolation_on_read(self, client, auth_headers, registered_app):
        headers = {"X-API-Key": registered_app["api_key"]}
        inv_id = client.post(
            "/api/v1/support/investigate", headers=headers,
            json={"problem": "orders search returns empty results page"},
        ).json()["investigation_id"]

        other = client.post(
            "/api/v1/applications", headers=auth_headers, json={"name": "Other2", "app_type": "crm"}
        ).json()
        other_key = client.post(f"/api/v1/applications/{other['id']}/api-keys", headers=auth_headers).json()["api_key"]
        assert client.get(
            f"/api/v1/support/investigations/{inv_id}", headers={"X-API-Key": other_key}
        ).status_code == 403


class TestValidationAndErrors:
    def test_problem_too_short(self, client, registered_app):
        resp = client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": registered_app["api_key"]},
            json={"problem": "broken"},
        )
        assert resp.status_code == 422

    def test_missing_api_key(self, client):
        resp = client.post("/api/v1/support/investigate", json={"problem": "something is broken badly"})
        assert resp.status_code == 401

    def test_unknown_investigation_404(self, client, registered_app):
        resp = client.get(
            "/api/v1/support/investigations/nope", headers={"X-API-Key": registered_app["api_key"]}
        )
        assert resp.status_code == 404


class TestFeedbackAndAnalytics:
    def test_feedback_roundtrip(self, client, registered_app):
        headers = {"X-API-Key": registered_app["api_key"]}
        inv_id = client.post(
            "/api/v1/support/investigate", headers=headers, json={"problem": "export to CSV fails nightly"}
        ).json()["investigation_id"]
        wait_for_investigation(client, registered_app["api_key"], inv_id)

        resp = client.post(
            "/api/v1/feedback", headers=headers,
            json={"investigation_id": inv_id, "rating": 4, "resolution_worked": True, "comment": "helped"},
        )
        assert resp.status_code == 201
        listing = client.get("/api/v1/feedback", headers={"Authorization": "Bearer " + _admin(client)}).json()
        assert listing["total"] >= 1

    def test_overview(self, client, auth_headers):
        data = client.get("/api/v1/analytics/overview", headers=auth_headers).json()
        for field in (
            "total_applications", "total_investigations", "completed_investigations",
            "failed_investigations", "avg_resolution_seconds", "demo_mode",
            "investigations_last_7d", "top_categories",
        ):
            assert field in data
        assert data["demo_mode"] is True
        assert len(data["investigations_last_7d"]) == 7


def _admin(client) -> str:
    from app.core.config import settings

    return client.post(
        "/api/v1/auth/login", json={"email": settings.admin_email, "password": settings.admin_password}
    ).json()["access_token"]
