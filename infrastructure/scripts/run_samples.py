#!/usr/bin/env python3
"""Run the three sample applications end-to-end against a running backend.

Prerequisites:
    cd backend && uvicorn app.main:app --port 8000
    cd universal-ai-support && python infrastructure/scripts/run_samples.py

The script registers each sample application, generates API keys, uploads its
documentation, submits a realistic incident, and prints the AI investigation
result. In demo mode (no LLM API keys configured) results are labelled MOCK.
"""
from __future__ import annotations

import os
import sys
import time
import pathlib

import httpx

BACKEND = os.environ.get("UAIS_BASE_URL", "http://localhost:8000/api/v1")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me-admin")

ROOT = pathlib.Path(__file__).resolve().parents[2]

SAMPLES = [
    {
        "name": "SampleApp Commerce",
        "app_type": "ecommerce",
        "description": "E-commerce storefront with checkout and payments",
        "docs": ["sample_applications/ecommerce/docs/payments-guide.md"],
        "incident": {
            "problem": "Customers cannot complete checkout: the payment fails with an unknown error at the final step since this morning.",
            "error_message": "PaymentGatewayException: charge declined (HTTP 500)",
            "logs": (
                "2026-01-15 10:22:31 ERROR payment-gateway: charge failed code=91 issuer_unavailable\n"
                "2026-01-15 10:22:31 INFO checkout: order 88123 marked PENDING_PAYMENT\n"
                "2026-01-15 10:22:32 WARN retry scheduled in 30s\n"
            ),
            "environment_info": {"service": "checkout", "version": "2.4.1"},
            "priority": "critical",
        },
    },
    {
        "name": "SampleCare Portal",
        "app_type": "healthcare",
        "description": "Patient portal with clinical report viewing",
        "docs": ["sample_applications/healthcare/docs/patient-portal-runbook.md"],
        "incident": {
            "problem": "Patient reports are not loading in the portal; users see a blank page where the report should render.",
            "error_message": "RecordsTimeoutException: document-store did not respond within 2000ms",
            "logs": (
                "2026-01-15 14:01:02 ERROR records-service: upstream timeout after 2000ms\n"
                "2026-01-15 14:01:02 WARN 502 returned to portal for report 4471\n"
            ),
            "environment_info": {"service": "records-service", "region": "eu-west"},
            "priority": "high",
        },
    },
    {
        "name": "CampusLearn LMS",
        "app_type": "education",
        "description": "Learning management system with SSO login",
        "docs": ["sample_applications/education/docs/lms-guide.md"],
        "incident": {
            "problem": "Students cannot log in to the LMS since the morning; SSO returns an error page.",
            "error_message": "InvalidSAMLResponse: assertion not yet valid (clock skew)",
            "logs": (
                "2026-01-15 08:15:11 ERROR auth-service: SAML assertion rejected: NotYetValid\n"
                "2026-01-15 08:15:11 WARN login failure rate 34% (threshold 5%)\n"
            ),
            "environment_info": {"service": "auth-service", "idp": "university-saml"},
            "priority": "high",
        },
    },
]


def main() -> int:
    client = httpx.Client(base_url=BACKEND, timeout=60)

    login = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    if login.status_code != 200:
        print(f"✗ login failed: {login.text}")
        return 1
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"✓ signed in as {ADMIN_EMAIL}")

    for sample in SAMPLES:
        print(f"\n=== {sample['name']} ===")
        existing = client.get("/applications", headers=headers, params={"page_size": 100}).json()
        app = next((a for a in existing["items"] if a["name"] == sample["name"]), None)
        if app is None:
            resp = client.post(
                "/applications",
                headers=headers,
                json={
                    "name": sample["name"],
                    "app_type": sample["app_type"],
                    "description": sample["description"],
                    "environment": "production",
                },
            )
            app = resp.json()
            print(f"✓ registered application {app['name']} ({app['id'][:8]}…)")
        else:
            print(f"• application already registered ({app['id'][:8]}…)")

        key_resp = client.post(f"/applications/{app['id']}/api-keys", headers=headers, params={"name": "sample"})
        api_key = key_resp.json()["api_key"]
        print(f"✓ API key generated ({api_key[:12]}… — shown once)")

        for doc_path in sample["docs"]:
            path = ROOT / doc_path
            up = httpx.post(
                f"{BACKEND}/knowledge/upload",
                headers={"X-API-Key": api_key},
                files={"file": (path.name, path.read_bytes())},
                timeout=60,
            )
            doc_id = up.json()["document_id"]
            for _ in range(60):
                doc = client.get(f"/knowledge/documents/{doc_id}", headers={"X-API-Key": api_key}).json()
                if doc["status"] in ("indexed", "failed"):
                    break
                time.sleep(0.3)
            print(f"✓ uploaded {path.name} → {doc['status']} ({doc['chunk_count']} chunks)")

        ticket = httpx.post(
            f"{BACKEND}/support/investigate",
            headers={"X-API-Key": api_key},
            json=sample["incident"],
            timeout=60,
        ).json()
        inv_id = ticket["investigation_id"]
        print(f"✓ incident submitted (mode={ticket['mode']}): {inv_id[:8]}…")

        for _ in range(150):
            inv = httpx.get(f"{BACKEND}/support/investigations/{inv_id}", headers={"X-API-Key": api_key}).json()
            if inv["status"] in ("completed", "failed"):
                break
            time.sleep(0.4)

        if inv["status"] != "completed":
            print(f"✗ investigation failed: {inv.get('error')}")
            continue

        result = httpx.get(f"{BACKEND}/support/investigations/{inv_id}/result", headers={"X-API-Key": api_key}).json()
        label = "MOCK" if result["mode"] == "mock" else "LIVE"
        print(f"\n  Result [{label} — confidence {result['confidence']:.0%}]")
        print(f"  Root cause   : {result['root_cause']}")
        print(f"  Solution     : {result['recommended_solution']}")
        print(f"  Plan steps   : {len(result['solution_steps'])} | verification: {len(result['verification_steps'])}")
        print(f"  Evidence     : {len(result['evidence'])} excerpt(s)")
        if result["requires_authorization"]:
            print(f"  ⚠ destructive steps require authorization: {result['authorized_actions']}")

    print("\nDone. Open http://localhost:5173 in the dashboard to see the results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
