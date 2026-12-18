"""Orchestrator: coordinates the agent pipeline, tracks progress, and
persists each stage so the dashboard can show live investigation status."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.agents import default_pipeline
from app.agents.base import InvestigationState
from app.core.logging import get_logger
from app.models import Application, Investigation

logger = get_logger(__name__)

STAGES = [
    "Request received",
    "Application validated",
    "Problem classified",
    "Knowledge retrieved",
    "Logs analyzed",
    "Root cause investigated",
    "Solution generated",
    "Verification completed",
]

AGENT_TO_STAGE = {
    "query_understanding": 2,
    "app_context": 2,
    "document_retrieval": 3,
    "log_analysis": 4,
    "investigation": 4,
    "root_cause": 5,
    "solution_planning": 6,
    "verification": 7,
}

STATUS_BY_STAGE = {
    2: "classified",
    3: "retrieving",
    4: "analyzing",
    5: "analyzing",
    6: "planning",
    7: "verifying",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _append_step(inv: Investigation, index: int, status: str, detail: str = "") -> None:
    steps = list(inv.steps or [])
    while len(steps) < len(STAGES):
        steps.append({"stage": STAGES[len(steps)], "status": "pending", "detail": ""})
    steps[index] = {"stage": STAGES[index], "status": status, "detail": detail, "ts": _now().isoformat()}
    inv.steps = steps


def run_investigation(db: Session, investigation_id: str) -> bool:
    """Execute the full pipeline for one investigation. Returns success."""
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if inv is None:
        logger.error("investigation_not_found", extra={"extra_fields": {"id": investigation_id}})
        return False
    if inv.status in ("completed",):
        return True

    app = db.query(Application).filter(Application.id == inv.application_id).first()
    if app is None:
        inv.status = "failed"
        inv.error = "application no longer exists"
        inv.completed_at = _now()
        db.commit()
        return False

    inv.status = "validated"
    inv.stage = 1
    inv.started_at = _now()
    _append_step(inv, 0, "done", "request accepted")
    _append_step(inv, 1, "done", f"application '{app.name}' validated")
    db.commit()

    state = InvestigationState(
        application={
            "id": app.id, "name": app.name, "app_type": app.app_type,
            "description": app.description, "environment": app.environment,
            "integration_details": app.integration_details or {},
        },
        problem=inv.problem_summary,
        error_message=inv.error_message or "",
        stack_trace=inv.stack_trace or "",
        logs=inv.app_logs or "",
        environment_info=inv.environment_info or {},
        metadata=inv.metadata_json or {},
    )

    pipeline = default_pipeline()
    try:
        for agent in pipeline:
            stage_idx = AGENT_TO_STAGE.get(agent.name, 1)
            inv.stage = stage_idx
            inv.status = STATUS_BY_STAGE.get(stage_idx, inv.status)
            _append_step(inv, stage_idx, "running")
            db.commit()

            state = agent.run(state)

            _append_step(inv, stage_idx, "done", state.trace[-1]["detail"] if state.trace else "")
            if agent.name == "query_understanding":
                inv.classification = state.classification
            db.commit()

        inv.result = state.result
        inv.confidence = float(state.result.get("confidence", 0.0))
        inv.status = "completed"
        inv.stage = len(STAGES) - 1
        _append_step(inv, len(STAGES) - 1, "done", "result ready")
        inv.completed_at = _now()
        db.commit()
        logger.info(
            "investigation_completed",
            extra={"extra_fields": {"id": inv.id, "confidence": inv.confidence, "mode": state.result.get("mode")}},
        )
        return True

    except Exception as exc:
        db.rollback()
        inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
        if inv is not None:
            inv.status = "failed"
            inv.error = f"{exc.__class__.__name__}: {exc}"
            idx = min(inv.stage, len(STAGES) - 1)
            steps = list(inv.steps or [])
            if len(steps) > idx:
                steps[idx] = {"stage": STAGES[idx], "status": "failed", "detail": inv.error}
                inv.steps = steps
            inv.completed_at = _now()
            db.commit()
        logger.error("investigation_failed", extra={"extra_fields": {"id": investigation_id, "error": str(exc)}})
        return False
