"""Agent 1: Query Understanding — classify the problem and its severity."""
from __future__ import annotations

from app.agents.base import BaseAgent, InvestigationState, sanitize_untrusted

VALID_CATEGORIES = {
    "authentication", "database", "network", "payment", "performance",
    "configuration", "integration", "data", "ui", "infrastructure",
}
VALID_SEVERITY = {"low", "medium", "high", "critical"}


class QueryUnderstandingAgent(BaseAgent):
    name = "query_understanding"

    def run(self, state: InvestigationState) -> InvestigationState:
        problem = sanitize_untrusted(state.problem)
        error = sanitize_untrusted(state.error_message)
        raw = self.provider.classify_issue(problem, error)

        category = str(raw.get("category", "other")).lower()
        if category not in VALID_CATEGORIES:
            category = "other"
        severity = str(raw.get("severity", "medium")).lower()
        if severity not in VALID_SEVERITY:
            severity = "medium"

        state.classification = {
            "category": category,
            "severity": severity,
            "summary": str(raw.get("summary", problem[:200])),
        }
        state.note(self.name, f"classified as {category}/{severity}")
        return state
