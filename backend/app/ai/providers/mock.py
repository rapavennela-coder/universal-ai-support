"""Mock provider: fully local, rule-based reasoning for demo mode.

It produces plausible-but-synthetic structured analyses derived ONLY from the
input text itself (keywords, app type, error codes). Every result it produces
is explicitly labelled mode="mock" so it can never be mistaken for a real
model's output. This keeps the complete pipeline demonstrable and testable
without paid API access, without faking success.
"""
from __future__ import annotations

import re

from app.ai.providers.base import AIProvider, LLMResponse
from app.embeddings import HashEmbedder

_RULES: list[dict] = [
    {
        "category": "payment",
        "keywords": ["payment", "checkout", "charge", "stripe", "transaction", "refund", "order"],
        "severity": "critical",
        "components": ["payment-gateway", "order-service"],
        "root_cause": (
            "Payment provider API rejecting/declining the charge — commonly an expired or "
            "invalid gateway credential, a changed webhook signature, or a decline code from "
            "the processor being surfaced as a generic 500."
        ),
        "solution": (
            "Validate the payment gateway credentials and environment (test vs live) in the "
            "application configuration, then replay a test charge in a sandbox account and "
            "compare the processor decline code with the application error."
        ),
        "steps": [
            "Check the payment service logs for the processor decline/error code of the failing transaction.",
            "Verify the gateway API key/secret is valid, unexpired and matches the active environment.",
            "Reproduce a minimal charge in the provider's sandbox to isolate credential vs request-shape errors.",
            "Confirm webhook signature verification secrets match between processor dashboard and app config.",
        ],
        "verify": [
            "Run a test transaction end-to-end in a non-production environment.",
            "Confirm successful transactions are recorded and webhooks are received.",
        ],
        "prevention": [
            "Add synthetic payment health checks and alert on processor error-rate spikes.",
            "Rotate gateway credentials on a schedule and store them in a secret manager.",
        ],
    },
    {
        "category": "authentication",
        "keywords": ["login", "auth", "session", "password", "token", "unauthorized", "401", "403", "credential"],
        "severity": "high",
        "components": ["auth-service", "identity-provider"],
        "root_cause": (
            "Authentication flow failure — typically expired/mismatched signing secrets, an "
            "identity-provider outage or rate limit, or stale sessions after a config change."
        ),
        "solution": (
            "Verify the auth service configuration (issuer, audience, signing keys) against the "
            "identity provider, check for provider-side errors in the auth logs, and validate a "
            "login for a known-good test account."
        ),
        "steps": [
            "Inspect auth-service logs for the failing logins and capture the exact error code.",
            "Verify token issuer/audience/signing-key configuration matches the identity provider.",
            "Check the identity provider status page or API for outages or rate limiting.",
            "Attempt a login with a known-good test account to separate config from account issues.",
        ],
        "verify": [
            "Confirm a test user can log in and receive a valid session token.",
            "Confirm previously failing requests now return 200.",
        ],
        "prevention": [
            "Monitor login failure rates and alert on abnormal spikes.",
            "Cache and auto-refresh identity provider signing keys with a TTL.",
        ],
    },
    {
        "category": "database",
        "keywords": ["database", "db", "query", "sql", "connection", "timeout", "deadlock", "migration", "pool"],
        "severity": "high",
        "components": ["database", "data-access-layer"],
        "root_cause": (
            "Database connectivity or query failure — exhausted connection pool, long-running "
            "query holding locks, or a schema drift between the deployed code and migrations."
        ),
        "solution": (
            "Inspect database connection metrics and slow-query logs, verify migration state "
            "against the deployed schema, and tune pool sizing or the offending query."
        ),
        "steps": [
            "Check database connection count vs pool limits at the time of failure.",
            "Review slow-query log and identify queries exceeding thresholds.",
            "Compare applied migrations with the code's expected schema version.",
            "Test the failing query manually with production-shaped data volumes.",
        ],
        "verify": [
            "Re-run the failing operation and confirm it succeeds within SLO.",
            "Monitor pool utilization stays below capacity after the change.",
        ],
        "prevention": [
            "Add pool-exhaustion and slow-query alerts.",
            "Enforce migration checks in the deployment pipeline.",
        ],
    },
    {
        "category": "integration",
        "keywords": ["report", "load", "fetch", "api", "external", "downstream", "webhook", "timeout", "502", "503"],
        "severity": "medium",
        "components": ["integration-layer", "upstream-service"],
        "root_cause": (
            "Downstream/upstream integration failure — the requested resource cannot be loaded "
            "because an upstream API call fails, times out, or returns an unexpected payload."
        ),
        "solution": (
            "Trace the failing request path, confirm upstream API availability and response "
            "schema, and add or fix timeouts/retries with a graceful fallback."
        ),
        "steps": [
            "Correlate the failing request with upstream API calls in the logs.",
            "Call the upstream endpoint directly to check availability and latency.",
            "Validate the response schema against what the code expects.",
            "Check recent upstream API version changes or deprecations.",
        ],
        "verify": [
            "Reload the affected resource and confirm it renders with correct data.",
            "Confirm error-rate dashboards return to baseline.",
        ],
        "prevention": [
            "Set explicit timeouts with bounded retries and circuit breakers on upstream calls.",
            "Contract-test upstream response schemas in CI.",
        ],
    },
    {
        "category": "configuration",
        "keywords": ["config", "env", "environment", "setting", "missing", "undefined", "deploy", "release"],
        "severity": "medium",
        "components": ["deployment-configuration"],
        "root_cause": (
            "Missing or incorrect runtime configuration introduced by a recent deploy or "
            "environment change."
        ),
        "solution": (
            "Diff the current environment configuration against the last known-good release and "
            "restore the missing/changed values, then redeploy and confirm."
        ),
        "steps": [
            "List the environment variables/config consumed by the failing component.",
            "Compare with the previous known-good deployment.",
            "Restore correct values through the secret manager and redeploy.",
        ],
        "verify": [
            "Confirm the failing feature works after redeploy.",
            "Check startup logs show no missing-config warnings.",
        ],
        "prevention": ["Validate required config at startup and fail fast with clear messages."],
    },
]


def _pick_rule(text: str) -> dict:
    lowered = (text or "").lower()
    best, best_score = _RULES[-1], 0
    for rule in _RULES:
        score = sum(1 for k in rule["keywords"] if k in lowered)
        if score > best_score:
            best, best_score = rule, score
    return best


def _sentences(text: str, limit: int = 4) -> list[str]:
    parts = [s.strip() for s in re.split(r"[.\n;]", text or "") if s.strip()]
    return parts[:limit]


class MockProvider(AIProvider):
    name = "mock"
    mode = "mock"

    def __init__(self) -> None:
        self._embedder = HashEmbedder()

    def generate_response(self, system_prompt: str, user_prompt: str, **kwargs) -> LLMResponse:
        rule = _pick_rule(user_prompt)
        return LLMResponse(
            text=(
                "[MOCK MODE] Rule-based analysis (no LLM credentials configured). "
                f"Best-matching knowledge area: {rule['category']}."
            ),
            model="mock-rules-v1",
            mode="mock",
        )

    def analyze_problem(self, problem: str, error_message: str, logs: str, context: dict) -> dict:
        blob = f"{problem} {error_message} {logs[:2000]} {context.get('app_type', '')}"
        rule = _pick_rule(blob)
        return {
            "summary": _sentences(problem)[0] if problem else error_message[:200],
            "symptoms": _sentences(f"{problem} {error_message}")[:4],
            "suspected_components": rule["components"],
            "severity": rule["severity"],
            "needs_more_info": [] if logs.strip() else ["application logs around the failure time"],
        }

    def classify_issue(self, problem: str, error_message: str) -> dict:
        rule = _pick_rule(f"{problem} {error_message}")
        return {
            "category": rule["category"],
            "severity": rule["severity"],
            "summary": (_sentences(problem)[0] if problem else error_message[:160]),
        }

    def generate_solution(self, analysis: dict, evidence: list[dict], classification: dict) -> dict:
        blob = f"{analysis.get('summary', '')} {classification.get('category', '')}"
        for ev in evidence:
            blob += " " + ev.get("excerpt", "")[:300]
        rule = _pick_rule(blob)
        top_evidence = evidence[:3]
        return {
            "problem_summary": analysis.get("summary") or classification.get("summary") or "Investigated problem",
            "symptoms": analysis.get("symptoms", []) or ["reported failure"],
            "root_cause": rule["root_cause"],
            "root_cause_confidence": 0.45 + min(0.35, 0.1 * len(top_evidence)),
            "facts": [f"Reported by the application: {s}" for s in analysis.get("symptoms", [])[:3]],
            "hypotheses": [rule["root_cause"]] if evidence else [
                rule["root_cause"],
                "Alternative cause cannot be ruled out: no evidence chunks matched this problem.",
            ],
            "investigation_steps": [
                "Classified the problem and identified suspected components.",
                f"Retrieved {len(evidence)} knowledge-base excerpt(s) for grounding." if evidence
                else "No relevant knowledge-base excerpts were found.",
                "Compared reported symptoms with known issue patterns.",
            ],
            "recommended_solution": rule["solution"],
            "solution_steps": rule["steps"],
            "verification_steps": rule["verify"],
            "prevention": rule["prevention"],
            "missing_information": analysis.get("needs_more_info", []),
            "confidence": 0.4 + min(0.4, 0.1 * len(top_evidence)),
        }

    def verify_solution(self, result: dict, evidence: list[dict]) -> dict:
        grounded = len(evidence) > 0
        return {
            "is_grounded": grounded,
            "notes": (
                "[MOCK MODE] Root cause consistent with retrieved evidence."
                if grounded else
                "[MOCK MODE] No evidence retrieved: root cause is a hypothesis, not a verified fact."
            ),
            "confidence_adjustment": 0.05 if grounded else -0.1,
        }

    def generate_embedding(self, text: str) -> list[float]:
        return self._embedder.embed(text)
