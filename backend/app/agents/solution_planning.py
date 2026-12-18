"""Agent 7: Solution Planning — turn the root cause into an actionable,
safe plan. Destructive operations are flagged for explicit human
authorization, never executed automatically."""
from __future__ import annotations

import re

from app.agents.base import BaseAgent, InvestigationState

DESTRUCTIVE_PATTERN = re.compile(
    r"(?i)\b(drop|delete|truncate|wipe|revoke|terminate|restart|reboot|"
    r"migrate|rollback|reset|force[- ]?push|disable|purge|overwrite)\b"
)


class SolutionPlanningAgent(BaseAgent):
    name = "solution_planning"

    def run(self, state: InvestigationState) -> InvestigationState:
        try:
            planned = self.provider.generate_solution(state.analysis, state.evidence, state.classification)
        except Exception as exc:
            state.note(self.name, f"AI planning step failed ({exc.__class__.__name__})")
            planned = {}

        solution_steps = [str(s) for s in planned.get("solution_steps", [])][:12]
        root_cause = state.result.get("root_cause", "")

        # Keep the stronger root cause from the dedicated analysis agent.
        if planned.get("root_cause") and (
            not root_cause or root_cause.startswith("Could not be determined")
        ):
            root_cause = str(planned["root_cause"])

        authorized_actions = sorted(
            {step for step in solution_steps if DESTRUCTIVE_PATTERN.search(step)}
        )
        state.result.update({
            "root_cause": root_cause,
            "recommended_solution": str(planned.get("recommended_solution", "")),
            "solution_steps": solution_steps,
            "verification_steps": [str(s) for s in planned.get("verification_steps", [])][:8],
            "prevention": [str(s) for s in planned.get("prevention", [])][:8],
            "requires_authorization": bool(authorized_actions),
            "authorized_actions": authorized_actions,
        })

        confidence = _clamp(planned.get("confidence", state.result.get("root_cause_confidence", 0.3)))
        if not state.evidence:
            confidence = min(confidence, 0.5)
        state.result["confidence"] = confidence
        state.note(
            self.name,
            f"plan generated ({len(solution_steps)} steps)"
            + ("; destructive actions require authorization" if authorized_actions else ""),
        )
        return state


def _clamp(value) -> float:
    try:
        return float(min(1.0, max(0.0, float(value))))
    except (TypeError, ValueError):
        return 0.3
