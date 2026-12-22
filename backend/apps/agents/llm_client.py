"""
Thin, cost-conscious LLM client supporting:
  1. Gemini Interactions API (`POST /v1beta/interactions`) with `x-goog-api-key`
  2. OpenAI Chat Completions API (JSON mode)

If no API key is configured in environment variables, returns None so agents
fall back transparently to deterministic local logic and record
`model_used='deterministic-fallback'` in AgentExecution logs.
"""

import json
import logging
import re

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            return None
    return None


def _extract_interaction_text(payload: dict) -> str:
    """Extract text output from Gemini Interactions API response shapes."""
    if not isinstance(payload, dict):
        return ""
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    outputs = payload.get("outputs") or []
    parts = []
    for item in outputs:
        if isinstance(item, dict):
            if isinstance(item.get("text"), str):
                parts.append(item["text"])
            elif isinstance(item.get("content"), str):
                parts.append(item["content"])
        elif isinstance(item, str):
            parts.append(item)
    if parts:
        return "\n".join(parts)
    output = payload.get("output")
    if isinstance(output, str):
        return output
    if isinstance(output, dict) and isinstance(output.get("text"), str):
        return output["text"]
    return ""


def call_llm_json(prompt: str, system_prompt: str = "") -> tuple[dict | None, str, int]:
    """
    Returns (parsed_json_or_None, model_label, estimated_tokens).
    """
    provider = getattr(settings, "LLM_PROVIDER", "gemini").lower()
    est_tokens = max(50, (len(prompt) + len(system_prompt)) // 4)

    if provider == "gemini" and getattr(settings, "GEMINI_API_KEY", ""):
        api_key = settings.GEMINI_API_KEY
        model_name = getattr(settings, "GEMINI_MODEL", "gemini-4-hydrogen")
        full_prompt = f"{system_prompt}\n\n{prompt}\n\nRespond with valid JSON only."
        try:
            resp = requests.post(
                GEMINI_INTERACTIONS_URL,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
                json={
                    "model": model_name,
                    "input": full_prompt,
                },
                timeout=30,
            )
            resp.raise_for_status()
            body = resp.json()
            text = _extract_interaction_text(body)
            data = _extract_json(text)
            if data:
                usage = body.get("usage") or {}
                total_tokens = usage.get("total_tokens") or (est_tokens + max(50, len(text) // 4))
                return data, f"gemini:{model_name}", int(total_tokens)
            logger.warning("Gemini Interactions API returned non-JSON text: %s", text[:200])
        except Exception as exc:
            logger.warning("Gemini Interactions API call failed, falling back: %s", exc)

    if provider == "openai" and getattr(settings, "OPENAI_API_KEY", ""):
        model_name = getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt or "Return valid JSON only."},
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
            )
            content = resp.choices[0].message.content or ""
            data = _extract_json(content)
            if data:
                usage = getattr(resp, "usage", None)
                total_tokens = getattr(usage, "total_tokens", est_tokens + 200)
                return data, f"openai:{model_name}", total_tokens
        except Exception as exc:
            logger.warning("OpenAI API call failed, falling back: %s", exc)

    return None, "deterministic-fallback", 0
