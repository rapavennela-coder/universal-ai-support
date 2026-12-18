"""Registration, authentication and API-key lifecycle tests."""
from __future__ import annotations

from app.core.security import generate_api_key, hash_api_key, redact_secrets


class TestAuth:
    def test_login_success(self, client, auth_headers):
        assert auth_headers["Authorization"].startswith("Bearer ")

    def test_login_wrong_password(self, client):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "wrong-password"},
        )
        assert resp.status_code == 401

    def test_me_requires_token(self, client):
        assert client.get("/api/v1/auth/me").status_code == 401

    def test_me_returns_user(self, client, auth_headers):
        resp = client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["role"] == "admin"


class TestApplicationRegistration:
    def test_register_and_list(self, client, auth_headers):
        resp = client.post(
            "/api/v1/applications",
            headers=auth_headers,
            json={"name": "Bank Portal", "app_type": "banking"},
        )
        assert resp.status_code == 201
        assert resp.json()["app_type"] == "banking"

        listing = client.get("/api/v1/applications", headers=auth_headers).json()
        assert listing["total"] >= 1

    def test_invalid_app_type_rejected(self, client, auth_headers):
        resp = client.post(
            "/api/v1/applications",
            headers=auth_headers,
            json={"name": "Bad", "app_type": "not-a-type"},
        )
        assert resp.status_code == 422

    def test_requires_auth(self, client):
        assert client.post("/api/v1/applications", json={"name": "X", "app_type": "saas"}).status_code == 401

    def test_api_key_shown_once(self, client, auth_headers):
        app = client.post(
            "/api/v1/applications", headers=auth_headers, json={"name": "KeyOnce", "app_type": "saas"}
        ).json()
        created = client.post(f"/api/v1/applications/{app['id']}/api-keys", headers=auth_headers).json()
        assert created["api_key"].startswith("uais_")
        keys = client.get(f"/api/v1/applications/{app['id']}/api-keys", headers=auth_headers).json()
        assert all("api_key" not in k for k in keys)
        assert all(k["key_prefix"] != created["api_key"] for k in keys)


class TestApiKeySecurity:
    def test_hash_is_not_reversible(self):
        raw = generate_api_key()
        h = hash_api_key(raw)
        assert raw not in h
        assert len(h) == 64

    def test_revoke_blocks_access(self, client, auth_headers, registered_app):
        app_id = registered_app["application"]["id"]
        key_id = client.get(f"/api/v1/applications/{app_id}/api-keys", headers=auth_headers).json()[0]["id"]
        assert client.delete(f"/api/v1/applications/{app_id}/api-keys/{key_id}", headers=auth_headers).status_code == 204
        resp = client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": registered_app["api_key"]},
            json={"problem": "payments are failing at checkout"},
        )
        assert resp.status_code == 403

    def test_invalid_key_rejected(self, client):
        resp = client.post(
            "/api/v1/support/investigate",
            headers={"X-API-Key": "uais_totally-invalid"},
            json={"problem": "something is broken badly"},
        )
        assert resp.status_code == 401


class TestRedaction:
    def test_secrets_redacted(self):
        text = 'config with api_key=abc123 and token: hunter2 and sk-abcdefghijklmnopqrstuvwx'
        out = redact_secrets(text)
        assert "abc123" not in out
        assert "hunter2" not in out
        assert "sk-abcdefghijklmnopqrstuvwx" not in out

    def test_uais_keys_redacted(self):
        out = redact_secrets("using key uais_AAAABBBBCCCCDDDDeeeeffffgggg")
        assert "uais_AAAABBBB" not in out
