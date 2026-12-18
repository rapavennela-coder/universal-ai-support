"""Agent 3: Document Retrieval — RAG search scoped to the requesting
application's namespace (tenant isolation enforced by the vector store)."""
from __future__ import annotations

from app.agents.base import BaseAgent, InvestigationState, sanitize_untrusted
from app.rag.retriever import build_evidence, retrieve


class DocumentRetrievalAgent(BaseAgent):
    name = "document_retrieval"

    def run(self, state: InvestigationState) -> InvestigationState:
        query_parts = [
            state.problem,
            state.error_message,
            f"type: {state.application.get('app_type', '')}",
        ]
        query = sanitize_untrusted(" \n".join(p for p in query_parts if p.strip()))
        try:
            chunks = retrieve(state.application["id"], query)
        except Exception as exc:            # retrieval must never crash the pipeline
            state.note(self.name, f"retrieval failed: {exc.__class__.__name__}")
            chunks = []
        state.evidence = build_evidence(chunks)
        state.note(self.name, f"retrieved {len(state.evidence)} evidence excerpt(s)")
        return state
