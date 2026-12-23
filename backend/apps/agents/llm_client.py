"""
Round 2 Upgraded LLM Client:
  - Supports Gemini Interactions API (`POST /v1beta/interactions`) & OpenAI Chat Completions
  - Structured JSON extraction & validation (required keys check)
  - Bounded exponential backoff retries for transient errors (429, 5xx, timeouts)
  - Explicit input/output token tracking & USD cost estimation
  - Safe deterministic fallback when API keys are missing or upstream fails
  - Never logs secrets or raw API keys
"""

from dataclasses import dataclass, field
import json
import logging
import re
import time
from typing import Iterable

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

# Published indicative per-1M token pricing (USD) — clearly marked as estimated.
MODEL_PRICING_PER_1M = {
    "gemini:gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini:gemini-4-hydrogen": (0.30, 2.50),
    "gemini:gemini-3.8-flash": (0.30, 2.50),
    "gemini:gemini-2.0-flash": (0.10, 0.40),
    "openai:gpt-4o-mini": (0.15, 0.60),
    "openai:gpt-4o": (2.50, 10.00),
}


@dataclass
class LLMCallResult:
    data: dict | None
    model_used: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    attempts: int = 1
    is_live_llm: bool = False
    error: str = ""
    raw_metadata: dict = field(default_factory=dict)


def estimate_cost_usd(model_label: str, input_tokens: int, output_tokens: int) -> float:
    in_rate, out_rate = MODEL_PRICING_PER_1M.get(model_label, (0.0, 0.0))
    return round((input_tokens / 1_000_000) * in_rate + (output_tokens / 1_000_000) * out_rate, 6)


def extract_json(text: str) -> dict | None:
    if not text or not isinstance(text, str):
        return None
    cleaned = text.strip()
    # Strip markdown code fences if model wrapped JSON
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        pass
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
    return None


def validate_json_keys(data: dict | None, required_keys: Iterable[str] | None) -> tuple[bool, str]:
    if not isinstance(data, dict):
        return False, "LLM response was not a valid JSON object."
    if not required_keys:
        return True, ""
    missing = [k for k in required_keys if k not in data]
    if missing:
        return False, f"LLM JSON missing required key(s): {', '.join(missing)}"
    return True, ""


def _extract_interaction_text(payload: dict) -> str:
    """Extract text output from all Gemini Interactions API response shapes (including `steps`)."""
    if not isinstance(payload, dict):
        return ""
    if isinstance(payload.get("output_text"), str) and payload["output_text"].strip():
        return payload["output_text"]

    parts = []
    # Official Interactions API: steps[].content[].text or outputs[].text
    for key in ("outputs", "steps", "candidates"):
        for item in (payload.get(key) or []):
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if isinstance(item.get("text"), str):
                    parts.append(item["text"])
                content = item.get("content")
                if isinstance(content, str):
                    parts.append(content)
                elif isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and isinstance(block.get("text"), str):
                            parts.append(block["text"])
                elif isinstance(content, dict) and isinstance(content.get("parts"), list):
                    for p in content["parts"]:
                        if isinstance(p, dict) and isinstance(p.get("text"), str):
                            parts.append(p["text"])
    if parts:
        return "\n".join(parts)

    output = payload.get("output")
    if isinstance(output, str):
        return output
    if isinstance(output, dict) and isinstance(output.get("text"), str):
        return output["text"]
    return ""


def call_llm_json_detailed(
    prompt: str,
    system_prompt: str = "",
    *,
    required_keys: Iterable[str] | None = None,
    sleep_fn=time.sleep,
) -> LLMCallResult:
    """
    Execute a structured JSON LLM call with bounded retries, exponential backoff,
    rate-limit handling, JSON schema validation, and cost accounting.
    """
    start = time.monotonic()
    provider = getattr(settings, "LLM_PROVIDER", "gemini").lower()
    timeout = int(getattr(settings, "LLM_TIMEOUT_SECONDS", 20))
    max_retries = max(0, int(getattr(settings, "LLM_MAX_RETRIES", 2)))
    est_in = max(20, (len(prompt) + len(system_prompt)) // 4)
    last_error = ""

    if provider == "gemini" and getattr(settings, "GEMINI_API_KEY", ""):
        model_name = getattr(settings, "GEMINI_MODEL", "gemini-4-hydrogen")
        model_label = f"gemini:{model_name}"
        full_prompt = f"{system_prompt}\n\n{prompt}\n\nRespond with a valid JSON object only."
        for attempt in range(1, max_retries + 2):
            try:
                resp = requests.post(
                    GEMINI_INTERACTIONS_URL,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": settings.GEMINI_API_KEY,
                    },
                    json={"model": model_name, "input": full_prompt},
                    timeout=timeout,
                )
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_error = f"HTTP {resp.status_code} from Gemini Interactions API"
                    logger.warning("Gemini transient error (attempt %d/%d): %s", attempt, max_retries + 1, last_error)
                    if attempt <= max_retries:
                        sleep_fn(min(4.0, 0.5 * (2 ** (attempt - 1))))
                        continue
                    break
                resp.raise_for_status()
                body = resp.json()
                text = _extract_interaction_text(body)
                data = extract_json(text)
                ok, reason = validate_json_keys(data, required_keys)
                if not ok:
                    last_error = reason
                    logger.warning("Gemini invalid JSON (attempt %d): %s", attempt, reason)
                    if attempt <= max_retries:
                        sleep_fn(0.3)
                        continue
                    break
                usage = body.get("usage") or {}
                in_tok = int(usage.get("total_input_tokens") or usage.get("input_tokens") or est_in)
                out_tok = int(usage.get("total_output_tokens") or usage.get("output_tokens") or max(20, len(text) // 4))
                out_tok += int(usage.get("total_thought_tokens") or 0)
                tot_tok = int(usage.get("total_tokens") or (in_tok + out_tok))
                cost = estimate_cost_usd(model_label, in_tok, out_tok)
                logger.warning("LLM_USAGE %s in=%s out=%s cost=%s", model_label, in_tok, out_tok, cost)
                return LLMCallResult(
                    data=data,
                    model_used=model_label,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    total_tokens=tot_tok,
                    cost_usd=cost,
                    latency_ms=int((time.monotonic() - start) * 1000),
                    attempts=attempt,
                    is_live_llm=True,
                )
            except requests.Timeout:
                last_error = f"Timeout after {timeout}s calling Gemini"
                if attempt <= max_retries:
                    sleep_fn(min(4.0, 0.5 * (2 ** (attempt - 1))))
                    continue
            except Exception as exc:
                last_error = str(exc)[:300]
                logger.warning("Gemini call error (attempt %d): %s", attempt, last_error)
                if attempt <= max_retries:
                    sleep_fn(0.5)
                    continue

    elif provider == "openai" and getattr(settings, "OPENAI_API_KEY", ""):
        model_name = getattr(settings, "OPENAI_MODEL", "gpt-4o-mini")
        model_label = f"openai:{model_name}"
        for attempt in range(1, max_retries + 2):
            try:
                from openai import OpenAI

                client = OpenAI(api_key=settings.OPENAI_API_KEY, timeout=timeout)
                resp = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt or "Return a valid JSON object only."},
                        {"role": "user", "content": prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.3,
                )
                content = resp.choices[0].message.content or ""
                data = extract_json(content)
                ok, reason = validate_json_keys(data, required_keys)
                if not ok:
                    last_error = reason
                    if attempt <= max_retries:
                        sleep_fn(0.3)
                        continue
                    break
                usage = getattr(resp, "usage", None)
                in_tok = int(getattr(usage, "prompt_tokens", est_in) or est_in)
                out_tok = int(getattr(usage, "completion_tokens", max(20, len(content) // 4)) or 20)
                tot_tok = int(getattr(usage, "total_tokens", in_tok + out_tok) or (in_tok + out_tok))
                cost = estimate_cost_usd(model_label, in_tok, out_tok)
                logger.warning("LLM_USAGE %s in=%s out=%s cost=%s", model_label, in_tok, out_tok, cost)
                return LLMCallResult(
                    data=data,
                    model_used=model_label,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    total_tokens=tot_tok,
                    cost_usd=cost,
                    latency_ms=int((time.monotonic() - start) * 1000),
                    attempts=attempt,
                    is_live_llm=True,
                )
            except Exception as exc:
                last_error = str(exc)[:300]
                if attempt <= max_retries:
                    sleep_fn(min(4.0, 0.5 * (2 ** (attempt - 1))))
                    continue

    return LLMCallResult(
        data=None,
        model_used="deterministic-fallback",
        input_tokens=0,
        output_tokens=0,
        total_tokens=0,
        cost_usd=0.0,
        latency_ms=int((time.monotonic() - start) * 1000),
        attempts=1,
        is_live_llm=False,
        error=last_error,
    )


def call_llm_json(prompt: str, system_prompt: str = "") -> tuple[dict | None, str, int]:
    """Backwards-compatible wrapper returning (data, model_label, total_tokens)."""
    res = call_llm_json_detailed(prompt, system_prompt=system_prompt)
    return res.data, res.model_used, res.total_tokens
