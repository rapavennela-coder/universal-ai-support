"""Agent 2: Application Context — load application identity and knowledge-base
health so downstream agents can ground their reasoning."""
from __future__ import annotations

from app.agents.base import BaseAgent, InvestigationState
from app.rag.vector_store import get_vector_store


class ApplicationContextAgent(BaseAgent):
    name = "app_context"

    def run(self, state: InvestigationState) -> InvestigationState:
        app = state.application
        store = get_vector_store()
        kb_chunks = store.count(app["id"])
        state.app_context = {
            "application_id": app["id"],
            "application_name": app["name"],
            "application_type": app.get("app_type", "other"),
            "environment": app.get("environment", "production"),
            "description": (app.get("description") or "")[:500],
            "knowledge_base_chunks": kb_chunks,
            "integration_details": app.get("integration_details", {}),
        }
        if kb_chunks == 0:
            state.note(self.name, "knowledge base is empty: results will rely on general reasoning only")
        else:
            state.note(self.name, f"knowledge base has {kb_chunks} indexed chunks")
        return state
