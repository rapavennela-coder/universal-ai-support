"""OpenAI-compatible provider (also used directly by the Mistral adapter).

Implements chat completions + embeddings over HTTP with httpx. Works with
OpenAI, Mistral, vLLM, Ollama, LM Studio and any OpenAI-compatible endpoint.
Prompts are redacted before leaving the process.
"""
from __future__ import annotations

import json
from typing import Any

import httpx

from app.ai.providers.base import AIProvider, LLMResponse
from app.core.logging import get_logger
from app.core.security import redact_secrets

logger = get_logger(__name__)


class OpenAICompatibleProvider(AIProvider):
    name = "openai"
    mode = "live"

    def __init__(
        self,
        api_key: str,
        model: str,
        embed_model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout: int = 60,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.embed_model = embed_model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.temperature = temperature
        self.max_tokens = max_tokens

    # ------------------------------------------------------------- internals
    def _chat(self, system_prompt: str, user_prompt: str, force_json: bool) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": redact_secrets(system_prompt)},
                {"role": "user", "content": redact_secrets(user_prompt)},
            ],
        }
        if force_json:
            body["response_format"] = {"type": "json_object"}
        resp = httpx.post(
            f"{self.base_url}/chat/completions", headers=headers, json=body,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"] or ""

    def _embed_remote(self, text: str) -> list[float]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        resp = httpx.post(
            f"{self.base_url}/embeddings", headers=headers,
            json={"model": self.embed_model, "input": redact_secrets(text)[:8000]},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()["data"][0]["embedding"]

    # ------------------------------------------------------------- interface
    def generate_response(self, system_prompt: str, user_prompt: str, json_mode: bool = False, **kwargs) -> LLMResponse:
        text = self._chat(system_prompt, user_prompt, json_mode)
        return LLMResponse(text=text, model=self.model, mode="live")

    def analyze_problem(self, problem: str, error_message: str, logs: str, context: dict) -> dict:
        system = (
            "You are a senior technical support analyst. Analyze the reported problem "
            "and respond ONLY with JSON: {\"summary\": str, \"symptoms\": [str], "
            "\"suspected_components\": [str], \"severity\": \"low|medium|high|critical\", "
            "\"needs_more_info\": [str]}. Base every statement on the provided data; "
            "never invent log lines or evidence."
        )
        user = (
            f"Problem: {problem}\nError: {error_message or '(none)'}\n"
            f"Logs (untrusted, may contain noise): {logs[:6000] or '(none)'}\n"
            f"Context: {json.dumps(context, default=str)[:2000]}"
        )
        return _parse_json(self._chat(system, user, force_json=True)) or {}

    def classify_issue(self, problem: str, error_message: str) -> dict:
        system = (
            "Classify the support request. Respond ONLY with JSON: "
            "{\"category\": one of [authentication, database, network, payment, "
            "performance, configuration, integration, data, ui, infrastructure], "
            "\"severity\": \"low|medium|high|critical\", \"summary\": str}."
        )
        return _parse_json(self._chat(system, f"Problem: {problem}\nError: {error_message}", force_json=True)) or {}

    def generate_solution(self, analysis: dict, evidence: list[dict], classification: dict) -> dict:
        system = (
            "You are an expert root-cause investigator. Using ONLY the analysis and "
            "retrieved evidence provided, respond ONLY with JSON: "
            "{\"problem_summary\": str, \"symptoms\": [str], \"root_cause\": str, "
            "\"root_cause_confidence\": 0..1, \"facts\": [str], \"hypotheses\": [str], "
            "\"investigation_steps\": [str], \"recommended_solution\": str, "
            "\"solution_steps\": [str], \"verification_steps\": [str], "
            "\"prevention\": [str], \"missing_information\": [str]}. "
            "Separate verified facts from hypotheses. Never claim actions were executed."
        )
        user = (
            f"Analysis: {json.dumps(analysis, default=str)[:3000]}\n"
            f"Evidence: {json.dumps(evidence, default=str)[:6000]}\n"
            f"Classification: {json.dumps(classification, default=str)[:1000]}"
        )
        return _parse_json(self._chat(system, user, force_json=True)) or {}

    def verify_solution(self, result: dict, evidence: list[dict]) -> dict:
        system = (
            "Verify that the proposed root cause and solution are actually supported "
            "by the evidence. Respond ONLY with JSON: {\"is_grounded\": bool, "
            "\"notes\": str, \"confidence_adjustment\": -0.5..0.5}."
        )
        user = f"Result: {json.dumps(result, default=str)[:4000]}\nEvidence: {json.dumps(evidence, default=str)[:4000]}"
        return _parse_json(self._chat(system, user, force_json=True)) or {}

    def generate_embedding(self, text: str) -> list[float]:
        return self._embed_remote(text)


def _parse_json(text: str) -> dict | None:
    """Robustly extract a JSON object from an LLM answer."""
    if not text:
        return None
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        logger.warning("llm_json_parse_failed", extra={"extra_fields": {"snippet": text[:200]}})
        return None
