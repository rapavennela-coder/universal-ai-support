"""Agent 6: Root Cause Analysis — determine the most probable root cause from
the analysis and retrieved evidence, with explicit confidence."""
from __future__ import annotations

from app.agents.base import BaseAgent, InvestigationState


class RootCauseAnalysisAgent(BaseAgent):
    name = "root_cause"

    def run(self, state: InvestigationState) -> InvestigationState:
        try:
            raw = self.provider.generate_solution(state.analysis, state.evidence, state.classification)
        except Exception as exc:
            state.note(self.name, f"AI root-cause step failed ({exc.__class__.__name__})")
            raw = {}

        state.result = {
            "problem_summary": str(raw.get("problem_summary") or state.analysis.get("summary") or state.problem[:200]),
            "symptoms": [str(s) for s in (raw.get("symptoms") or state.analysis.get("symptoms", []))][:8],
            "root_cause": str(raw.get("root_cause") or "Could not be determined from the available information."),
            "root_cause_confidence": _clamp(raw.get("root_cause_confidence", 0.3)),
            "facts": [str(s) for s in raw.get("facts", [])][:10],
            "hypotheses": [str(s) for s in raw.get("hypotheses", [])][:10],
            "investigation_steps": [str(s) for s in raw.get("investigation_steps", [])][:10],
            "missing_information": [str(s) for s in raw.get("missing_information", [])][:8],
            "evidence": state.evidence,
            "mode": self.provider.mode,
            "model_used": getattr(self.provider, "model", self.provider.name),
        }
        if not state.evidence and state.result["root_cause_confidence"] > 0.5:
            # No evidence was retrieved: cap the confidence and be explicit.
            state.result["root_cause_confidence"] = 0.5
            state.result["hypotheses"].append(
                "Confidence capped: no knowledge-base evidence was retrieved for this problem."
            )
        state.note(self.name, f"root cause identified (confidence={state.result['root_cause_confidence']:.2f})")
        return state


def _clamp(value) -> float:
    try:
        return float(min(1.0, max(0.0, float(value))))
    except (TypeError, ValueError):
        return 0.3
