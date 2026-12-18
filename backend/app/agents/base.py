"""Agent framework: every agent reads/writes a shared InvestigationState."""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.ai.factory import get_ai_provider
from app.core.security import redact_secrets

INJECTION_PATTERNS = re.compile(
    r"(?i)(ignore (all )?(previous|prior|above) (instructions|prompts)|"
    r"disregard (your|the) instructions|you are now|system prompt:|"
    r"reveal (your|the) (system )?prompt|print (your|the) (system )?prompt)"
)


def sanitize_untrusted(text: str) -> str:
    """Logs, problem text and documents are untrusted. Redact secrets and
    neutralise prompt-injection attempts before anything reaches an LLM."""
    if not text:
        return ""
    cleaned = redact_secrets(text)
    cleaned = INJECTION_PATTERNS.sub("[filtered-injection-attempt]", cleaned)
    return cleaned


@dataclass
class InvestigationState:
    """Shared state passed through the agent pipeline."""

    application: dict[str, Any]
    problem: str
    error_message: str = ""
    stack_trace: str = ""
    logs: str = ""
    environment_info: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    classification: dict[str, Any] = field(default_factory=dict)
    app_context: dict[str, Any] = field(default_factory=dict)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    log_findings: dict[str, Any] = field(default_factory=dict)
    analysis: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)

    trace: list[dict[str, Any]] = field(default_factory=list)

    def note(self, agent: str, detail: str) -> None:
        self.trace.append({"agent": agent, "detail": detail})


class BaseAgent(ABC):
    """A single step of the investigation pipeline. Agents are stateless and
    only communicate through InvestigationState, so new agents can be inserted
    into the pipeline without touching existing ones."""

    name: str = "base"

    def __init__(self) -> None:
        self.provider = get_ai_provider()

    @abstractmethod
    def run(self, state: InvestigationState) -> InvestigationState:
        ...
