"""Universal AI Support — Python SDK.

pip install -e sdk/python

Usage:
    from uni_support import UniSupport

    uais = UniSupport(base_url="http://localhost:8000/api/v1", api_key="uais_...")
    ticket = uais.investigate(problem="Payment failing at checkout", error_message="500")
    result = uais.wait_for_result(ticket["investigation_id"])
"""
from __future__ import annotations

import time
import uuid
from typing import Any

import httpx

DEFAULT_TIMEOUT = 30.0
POLL_INTERVAL = 1.0
POLL_TIMEOUT = 300.0


class UniSupportError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(f"HTTP {status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail


class UniSupport:
    """Client for the Universal AI Support System REST API."""

    def __init__(self, base_url: str, api_key: str, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    # ------------------------------------------------------------------ core
    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = {"X-API-Key": self.api_key, **kwargs.pop("headers", {})}
        try:
            resp = httpx.request(
                method, f"{self.base_url}{path}", headers=headers, timeout=self.timeout, **kwargs
            )
        except httpx.HTTPError as exc:
            raise UniSupportError(0, f"connection error: {exc}") from exc
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise UniSupportError(resp.status_code, str(detail))
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    # ----------------------------------------------------------- support API
    def investigate(
        self,
        problem: str,
        error_message: str = "",
        stack_trace: str = "",
        logs: str = "",
        environment_info: dict | None = None,
        metadata: dict | None = None,
        priority: str = "normal",
        request_id: str | None = None,
    ) -> dict:
        """Submit a problem for AI investigation. Idempotent per request_id."""
        return self._request(
            "POST", "/support/investigate",
            json={
                "problem": problem,
                "error_message": error_message,
                "stack_trace": stack_trace,
                "logs": logs,
                "environment_info": environment_info or {},
                "metadata": metadata or {},
                "priority": priority,
                "request_id": request_id or str(uuid.uuid4()),
            },
        )

    def get_investigation(self, investigation_id: str) -> dict:
        return self._request("GET", f"/support/investigations/{investigation_id}")

    def get_result(self, investigation_id: str) -> dict:
        return self._request("GET", f"/support/investigations/{investigation_id}/result")

    def wait_for_result(self, investigation_id: str, timeout: float = POLL_TIMEOUT) -> dict:
        """Poll until the investigation completes, then return the result."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            inv = self.get_investigation(investigation_id)
            if inv["status"] == "completed":
                return self.get_result(investigation_id)
            if inv["status"] == "failed":
                raise UniSupportError(500, f"investigation failed: {inv.get('error')}")
            time.sleep(POLL_INTERVAL)
        raise TimeoutError(f"investigation {investigation_id} did not finish in {timeout}s")

    # ------------------------------------------------------------- knowledge
    def upload_document(self, filename: str, content: bytes | str) -> dict:
        data = content.encode() if isinstance(content, str) else content
        resp = httpx.post(
            f"{self.base_url}/knowledge/upload",
            headers={"X-API-Key": self.api_key},
            files={"file": (filename, data)},
            timeout=self.timeout,
        )
        if resp.status_code >= 400:
            raise UniSupportError(resp.status_code, resp.text)
        return resp.json()

    # -------------------------------------------------------------- feedback
    def send_feedback(self, investigation_id: str, rating: int, resolution_worked: bool | None = None, comment: str = "") -> dict:
        return self._request(
            "POST", "/feedback",
            json={
                "investigation_id": investigation_id,
                "rating": rating,
                "resolution_worked": resolution_worked,
                "comment": comment,
            },
        )
