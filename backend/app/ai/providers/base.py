"""Abstract AI provider interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class LLMResponse:
    text: str
    model: str
    mode: str = "live"                      # live | mock
    usage: dict = field(default_factory=dict)


@dataclass
class Classification:
    category: str
    severity: str
    summary: str
    required_workflow: str = "standard"


class AIProvider(ABC):
    """Common interface every LLM/embedding backend must implement."""

    name: str = "base"
    mode: str = "live"

    # ---- generation -------------------------------------------------
    @abstractmethod
    def generate_response(self, system_prompt: str, user_prompt: str, **kwargs) -> LLMResponse:
        ...

    # ---- structured helpers ----------------------------------------
    @abstractmethod
    def analyze_problem(self, problem: str, error_message: str, logs: str, context: dict) -> dict:
        """Return {summary, symptoms[], suspected_components[], severity}."""

    @abstractmethod
    def classify_issue(self, problem: str, error_message: str) -> dict:
        """Return {category, severity, summary}."""

    @abstractmethod
    def generate_solution(self, analysis: dict, evidence: list[dict], classification: dict) -> dict:
        """Return the structured investigation result (root cause + plan)."""

    @abstractmethod
    def verify_solution(self, result: dict, evidence: list[dict]) -> dict:
        """Return {is_grounded, notes, confidence_adjustment}."""

    # ---- embeddings -------------------------------------------------
    @abstractmethod
    def generate_embedding(self, text: str) -> list[float]:
        ...
