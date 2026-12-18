"""Agent registry: ordered pipeline definition. Adding an agent = append a
class here; the orchestrator handles the rest."""
from __future__ import annotations

from app.agents.app_context import ApplicationContextAgent
from app.agents.base import BaseAgent
from app.agents.document_retrieval import DocumentRetrievalAgent
from app.agents.investigation import InvestigationAgent
from app.agents.log_analysis import LogAnalysisAgent
from app.agents.query_understanding import QueryUnderstandingAgent
from app.agents.root_cause import RootCauseAnalysisAgent
from app.agents.solution_planning import SolutionPlanningAgent
from app.agents.verification import VerificationAgent


def default_pipeline() -> list[BaseAgent]:
    return [
        QueryUnderstandingAgent(),
        ApplicationContextAgent(),
        DocumentRetrievalAgent(),
        LogAnalysisAgent(),
        InvestigationAgent(),
        RootCauseAnalysisAgent(),
        SolutionPlanningAgent(),
        VerificationAgent(),
    ]
