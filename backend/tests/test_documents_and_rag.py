"""Document pipeline: extraction, chunking, upload, retrieval, isolation."""
from __future__ import annotations

import io

from app.rag.chunker import chunk_pages
from tests.conftest import wait_for_investigation

PAYMENT_DOC = """# Payment Gateway Guide

Transactions are processed through the payment-gateway service.
A 500 error at checkout usually means the gateway API key is invalid or expired.

## Decline codes

code 05: card declined. code 51: insufficient funds.
code 91: issuer unavailable; retry with backoff.

## Webhooks

Webhook signatures must match the secret configured in the dashboard.
"""


def _upload_doc(client, api_key: str, filename: str, content: str) -> dict:
    resp = client.post(
        "/api/v1/knowledge/upload",
        headers={"X-API-Key": api_key},
        files={"file": (filename, io.BytesIO(content.encode()), "text/plain")},
    )
    assert resp.status_code == 202, resp.text
    result = resp.json()
    _wait_indexed(client, api_key, result["document_id"])
    return result


def _wait_indexed(client, api_key: str, doc_id: str, timeout: float = 15.0) -> dict:
    import time

    deadline = time.time() + timeout
    got = {}
    while time.time() < deadline:
        got = client.get(f"/api/v1/knowledge/documents/{doc_id}", headers={"X-API-Key": api_key}).json()
        if got.get("status") in ("indexed", "failed"):
            return got
        time.sleep(0.2)
    return got


class TestChunking:
    def test_chunks_are_bounded_and_overlapping(self):
        pages = [{"page": 1, "text": PAYMENT_DOC * 20}]
        chunks = chunk_pages(pages, "app1", "doc1", "guide.md", chunk_size_words=80, overlap_words=10)
        assert len(chunks) > 1
        for c in chunks:
            assert len(c.text.split()) <= 80 + 10
        assert chunks[0].meta == {}
        assert chunks[0].page == 1

    def test_metadata_preserved(self):
        chunks = chunk_pages([{"page": 3, "text": PAYMENT_DOC}], "app1", "doc1", "guide.md")
        assert chunks[0].document_id == "doc1"
        assert chunks[0].application_id == "app1"
        assert chunks[0].filename == "guide.md"
        assert chunks[0].page == 3

    def test_page_boundaries_kept(self):
        pages = [{"page": 1, "text": "alpha content here"}, {"page": 2, "text": "beta content here"}]
        chunks = chunk_pages(pages, "app1", "doc1", "x.txt", chunk_size_words=2, overlap_words=0)
        assert any(c.page == 1 for c in chunks)
        assert any(c.page == 2 for c in chunks)


class TestUploadAndRetrieval:
    def test_upload_indexes_document(self, client, registered_app):
        result = _upload_doc(client, registered_app["api_key"], "payments.md", PAYMENT_DOC)
        got = client.get(
            f"/api/v1/knowledge/documents/{result['document_id']}",
            headers={"X-API-Key": registered_app["api_key"]},
        ).json()
        assert got["status"] == "indexed", got
        assert got["chunk_count"] >= 1

    def test_unsupported_file_type(self, client, registered_app):
        resp = client.post(
            "/api/v1/knowledge/upload",
            headers={"X-API-Key": registered_app["api_key"]},
            files={"file": ("evil.exe", io.BytesIO(b"MZ..."), "application/octet-stream")},
        )
        assert resp.status_code == 415

    def test_retrieval_finds_relevant_document(self, client, registered_app):
        _upload_doc(client, registered_app["api_key"], "payments.md", PAYMENT_DOC)
        from app.rag.retriever import retrieve

        chunks = retrieve(registered_app["application"]["id"], "checkout payment failing error code")
        assert chunks, "expected retrieval hits for the indexed payment doc"
        assert any("gateway" in c.text.lower() for c in chunks)

    def test_tenant_isolation(self, client, auth_headers, registered_app):
        """Documents of app A must never be retrievable for app B."""
        _upload_doc(client, registered_app["api_key"], "payments.md", PAYMENT_DOC)

        other = client.post(
            "/api/v1/applications", headers=auth_headers, json={"name": "Health App", "app_type": "healthcare"}
        ).json()
        other_key = client.post(f"/api/v1/applications/{other['id']}/api-keys", headers=auth_headers).json()["api_key"]
        _upload_doc(client, other_key, "health.md", "# Patient Portal\nReports load from the records service.")

        from app.rag.retriever import retrieve

        a_id = registered_app["application"]["id"]
        for other_app_id in [other["id"]]:
            chunks = retrieve(other_app_id, "payment gateway decline code checkout")
            assert all("payment-gateway" not in c.text or other_app_id == a_id for c in chunks)
        # and app A's namespace returns its own doc
        chunks = retrieve(a_id, "payment gateway decline code checkout")
        assert chunks and all(c.document_id for c in chunks)

    def test_delete_document_removes_chunks(self, client, registered_app):
        result = _upload_doc(client, registered_app["api_key"], "todelete.md", PAYMENT_DOC)
        doc_id = result["document_id"]
        app_id = registered_app["application"]["id"]
        assert client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers={"X-API-Key": registered_app["api_key"]}).status_code == 204
        from app.rag.vector_store import get_vector_store

        assert get_vector_store().count(app_id) == 0
