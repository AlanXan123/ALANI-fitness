"""The ONLY place that talks to the LLM. Everyone (generator, adapter, coach) uses chat_json().

Works with any OpenAI-compatible endpoint (OpenRouter, OpenAI, Groq, Ollama...).
LLM_MODE=mock never touches the network: the caller passes `mock` = a function that
builds a deterministic fake answer. Tests and offline demos use this mode.
"""
from __future__ import annotations

import json
import os
import re
from typing import Callable, Optional

import httpx


class LLMError(RuntimeError):
    """The LLM could not be reached or did not return JSON."""


def mode() -> str:
    return os.getenv("LLM_MODE", "real").strip().lower()


def _parse_json(text: str) -> dict:
    """Models often wrap JSON in ```json fences or add a sentence; take the outer {...}."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise LLMError(f"no JSON object in answer: {text[:200]!r}")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError(f"invalid JSON: {exc}") from exc


def chat_json(system: str, user: str, mock: Optional[Callable[[], dict]] = None,
              temperature: Optional[float] = None) -> dict:
    """Send one system + user message, return the answer parsed as a JSON object."""
    if mode() == "mock":
        return mock() if mock else {}

    base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
    model = os.getenv("LLM_MODEL", "")
    api_key = os.getenv("LLM_API_KEY", "")
    if not base_url or not model:
        raise LLMError("LLM_BASE_URL and LLM_MODEL must be set (or use LLM_MODE=mock)")
    if temperature is None:
        temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))

    body = {
        "model": model,
        "temperature": temperature,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    url = f"{base_url}/chat/completions"
    try:
        resp = httpx.post(url, json=body, headers=headers, timeout=90)
        if resp.status_code == 400:
            # Some providers/models do not support response_format: retry without it.
            body.pop("response_format")
            resp = httpx.post(url, json=body, headers=headers, timeout=90)
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"LLM request failed: {exc}") from exc
    return _parse_json(content or "")
