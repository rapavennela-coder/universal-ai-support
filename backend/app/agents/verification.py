"""Agent 8: Verification — check the result is grounded in the retrieved
evidence, adjust confidence, and finalise the investigation output."""
from __future__ import annotations

from app.agents.base import BaseAgent, InvestigationState


class VerificationAgent(BaseAgent):
    name = "verification"

    def run(self, state: InvestigationState) -> InvestigationState:
        try:
            verdict = self.provider.verify_solution(state.result, state.evidence)
        except Exception as exc:
            state.note(self.name, f"AI verification step failed ({exc.__class__.__name__})")
            verdict = {}

        adjustment = 0.0
        try:
            adjustment = float(verdict.get("confidence_adjustment", 0.0))
        except (TypeError, ValueError):
            pass
        adjustment = max(-0.3, min(0.3, adjustment))

        confidence = max(0.0, min(1.0, state.result.get("confidence", 0.3) + adjustment))
        state.result["confidence"] = round(confidence, 3)
        state.result["verification"] = {
            "is_grounded": bool(verdict.get("is_grounded", bool(state.evidence))),
            "notes": str(verdict.get("notes", ""))[:500],
            "mode": self.provider.mode,
        }
        state.verification = state.result["verification"]
        state.note(self.name, f"verification done (final confidence={state.result['confidence']:.2f})")
        return state
