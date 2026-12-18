"""Google Gemini provider (REST API, no vendor SDK needed)."""
from __future__ import annotations

import json
from typing import Any

import httpx

from app.ai.providers.base import AIProvider, LLMResponse
from app.core.logging import get_logger
from app.core.security import redact_secrets

logger = get_logger(__name__)

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(AIProvider):
    name = "gemini"
    mode = "live"

    def __init__(self, api_key: str, model: str, embed_model: str, timeout: int = 60, **kwargs) -> None:
        self.api_key = api_key
        self.model = model
        self.embed_model = embed_model
        self.timeout = timeout

    def _generate(self, system_prompt: str, user_prompt: str, force_json: bool) -> str:
        body: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": redact_secrets(system_prompt)}]},
            "contents": [{"role": "user", "parts": [{"text": redact_secrets(user_prompt)}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 2048,
                **({"responseMimeType": "application/json"} if force_json else {}),
            },
        }
        resp = httpx.post(
            f"{GEMINI_BASE}/models/{self.model}:generateContent",
            params={"key": self.api_key}, json=body, timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _parse(self, text: str) -> dict:
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.startswith("json"):
                text = text[4:]
        start, end = text.find("{"), text.rfind("}")
        try:
            return json.loads(text[start:end + 1])
        except (json.JSONDecodeError, ValueError):
            return {}

    def generate_response(self, system_prompt: str, user_prompt: str, json_mode: bool = False, **kwargs) -> LLMResponse:
        return LLMResponse(text=self._generate(system_prompt, user_prompt, json_mode), model=self.model, mode="live")

    def analyze_problem(self, problem: str, error_message: str, logs: str, context: dict) -> dict:
        system = (
            "You are a senior technical support analyst. Respond ONLY with JSON: "
            "{\"summary\": str, \"symptoms\": [str], \"suspected_components\": [str], "
            "\"severity\": \"low|medium|high|critical\", \"needs_more_info\": [str]}. "
            "Never invent log lines or evidence."
        )
        user = f"Problem: {problem}\nError: {error_message}\nLogs: {logs[:6000]}\nContext: {json.dumps(context, default=str)[:2000]}"
        return self._parse(self._generate(system, user, True))

    def classify_issue(self, problem: str, error_message: str) -> dict:
        system = (
            "Classify the support request. Respond ONLY with JSON: "
            "{\"category\": str, \"severity\": \"low|medium|high|critical\", \"summary\": str}."
        )
        return self._parse(self._generate(system, f"Problem: {problem}\nError: {error_message}", True))

    def generate_solution(self, analysis: dict, evidence: list[dict], classification: dict) -> dict:
        system = (
            "You are an expert root-cause investigator. Respond ONLY with JSON: "
            "{\"problem_summary\": str, \"symptoms\": [str], \"root_cause\": str, "
            "\"root_cause_confidence\": 0..1, \"facts\": [str], \"hypotheses\": [str], "
            "\"investigation_steps\": [str], \"recommended_solution\": str, "
            "\"solution_steps\": [str], \"verification_steps\": [str], "
            "\"prevention\": [str], \"missing_information\": [str]}. "
            "Separate verified facts from hypotheses and never invent evidence."
        )
        user = (
            f"Analysis: {json.dumps(analysis, default=str)[:3000]}\n"
            f"Evidence: {json.dumps(evidence, default=str)[:6000]}\n"
            f"Classification: {json.dumps(classification, default=str)[:1000]}"
        )
        return self._parse(self._generate(system, user, True))

    def verify_solution(self, result: dict, evidence: list[dict]) -> dict:
        system = (
            "Verify grounding of the solution. Respond ONLY with JSON: "
            "{\"is_grounded\": bool, \"notes\": str, \"confidence_adjustment\": -0.5..0.5}."
        )
        user = f"Result: {json.dumps(result, default=str)[:4000]}\nEvidence: {json.dumps(evidence, default=str)[:4000]}"
        return self._parse(self._generate(system, user, True))

    def generate_embedding(self, text: str) -> list[float]:
        resp = httpx.post(
            f"{GEMINI_BASE}/models/{self.embed_model}:embedContent",
            params={"key": self.api_key},
            json={"model": f"models/{self.embed_model}", "content": {"parts": [{"text": redact_secrets(text)[:8000]}]}},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()["embedding"]["values"]
