"""Agent 4: Log Analysis — deterministic, evidence-preserving log inspection.

Reports ONLY what is actually present in the supplied logs. Nothing is
invented: if no logs were provided, that is stated explicitly and downstream
agents are told to treat the root cause as a hypothesis.
"""
from __future__ import annotations

import re
from collections import Counter

from app.agents.base import BaseAgent, InvestigationState, sanitize_untrusted

ERROR_LINE_RE = re.compile(r"(?i)^\s*\[?(?:\d{4}-\d{2}-\d{2}[T ][\d:.Z+-]*\s*)?\[?(error|critical|fatal|exception|warn(?:ing)?)\]?[:\s]?(.*)$")
EXCEPTION_RE = re.compile(r"(?i)([\w.]+(?:Error|Exception|Fault|Timeout))\b(?::\s*(.*))?")
STATUS_RE = re.compile(r"\b(4\d\d|5\d\d)\b")


class LogAnalysisAgent(BaseAgent):
    name = "log_analysis"

    def run(self, state: InvestigationState) -> InvestigationState:
        logs = sanitize_untrusted(state.logs or "")
        stack = sanitize_untrusted(state.stack_trace or "")
        blob = f"{stack}\n{logs}".strip()

        if not blob:
            state.log_findings = {
                "logs_provided": False,
                "error_lines": [],
                "exceptions": [],
                "http_status_counts": {},
                "note": "No logs or stack trace were supplied; root cause will be hypothesis-level.",
            }
            state.note(self.name, "no logs provided")
            return state

        error_lines: list[str] = []
        for line in blob.splitlines():
            if ERROR_LINE_RE.match(line.strip()) and len(line.strip()) < 500:
                error_lines.append(line.strip()[:500])

        exceptions = [
            {"type": m.group(1), "message": (m.group(2) or "")[:200]}
            for m in EXCEPTION_RE.finditer(blob)
        ][:10]

        statuses = Counter(STATUS_RE.findall(blob))

        state.log_findings = {
            "logs_provided": True,
            "error_lines": error_lines[:15],
            "exceptions": exceptions,
            "http_status_counts": dict(statuses),
            "note": f"Analyzed {len(blob.splitlines())} log/trace lines; reported verbatim findings only.",
        }
        state.note(
            self.name,
            f"found {len(error_lines)} error line(s), {len(exceptions)} exception(s)"
            + (f", status counts {dict(statuses)}" if statuses else ""),
        )
        return state
