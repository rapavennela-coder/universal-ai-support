"""Agent 5: Investigation — correlate symptoms, logs and evidence into a
grounded analysis."""
from __future__ import annotations

from app.agents.base import BaseAgent, InvestigationState, sanitize_untrusted


class InvestigationAgent(BaseAgent):
    name = "investigation"

    def run(self, state: InvestigationState) -> InvestigationState:
        context = {
            "application_type": state.application.get("app_type", "other"),
            "environment": state.application.get("environment", "production"),
            "category": state.classification.get("category"),
            "kb_chunks": state.app_context.get("knowledge_base_chunks", 0),
        }
        try:
            analysis = self.provider.analyze_problem(
                sanitize_untrusted(state.problem),
                sanitize_untrusted(state.error_message),
                sanitize_untrusted(state.logs)[:6000],
                context,
            )
        except Exception as exc:
            state.note(self.name, f"AI analysis failed ({exc.__class__.__name__}); using log findings only")
            analysis = {
                "summary": sanitize_untrusted(state.problem)[:200],
                "symptoms": [sanitize_untrusted(state.error_message)[:200]] if state.error_message else [],
                "suspected_components": [],
                "severity": state.classification.get("severity", "medium"),
                "needs_more_info": ["full application logs around the failure time"],
            }

        analysis.setdefault("symptoms", [])
        analysis.setdefault("suspected_components", [])
        analysis.setdefault("severity", state.classification.get("severity", "medium"))
        if state.log_findings.get("exceptions"):
            analysis["observed_exceptions"] = state.log_findings["exceptions"][:5]
        if state.log_findings.get("http_status_counts"):
            analysis["observed_status_codes"] = state.log_findings["http_status_counts"]
        state.analysis = analysis
        state.note(self.name, f"analysis complete (severity={analysis.get('severity')})")
        return state
