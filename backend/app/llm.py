"""The ONLY place that talks to the LLM. Everyone (generator, adapter, coach) uses chat_json().

Works with any OpenAI-compatible endpoint (OpenRouter, OpenAI, Groq, Ollama...).
LLM_MODE=mock never touches the network: the caller passes `mock` = a function that
builds a deterministic fake answer. Tests and offline demos use this mode.
"""
from __future__ import annotations

import json
import math
import os
import re
from typing import Callable, Optional

import httpx


class LLMError(RuntimeError):
    """Configuration, request or response failure with a message safe to log."""


class LLMOutputError(LLMError):
    """The provider answered, but the model needs to correct its JSON."""


def mode() -> str:
    return os.getenv("LLM_MODE", "real").strip().lower()


def _parse_json(text: str) -> dict:
    """Allow prose or Markdown around one object. Keep array brackets and extra objects visible."""
    start = re.search(r"[\[{]", text)
    if not start:
        raise LLMOutputError("Return one JSON object with no extra text.")
    try:
        value, end = json.JSONDecoder().raw_decode(text, start.start())
    except (ValueError, RecursionError):
        raise LLMOutputError("Invalid JSON. Return one complete JSON object.") from None
    if not isinstance(value, dict) or re.search(r"[{}\[\]]", text[end:]):
        raise LLMOutputError("Return exactly one JSON object, without an array or extra objects.")
    return value


def _unsupported_format(response: httpx.Response) -> bool:
    """Only retry a 400 that identifies an unsupported JSON-mode option."""
    if response.status_code != 400:
        return False
    # A provider can echo the entire request beside an unrelated error.
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        payload = response.text
    error = payload.get("error", payload) if isinstance(payload, dict) else payload
    if isinstance(error, dict):
        param = error.get("param")
        if param and not str(param).startswith("response_format"):
            return False
        error = " ".join(error[k] for k in ("message", "detail", "param", "code", "type")
                         if isinstance(error.get(k), str))
    if not isinstance(error, str):
        return False
    error = error.lower().replace("_", " ")
    mentions_format = any(term in error for term in ("response format", "json object", "json mode"))
    unsupported = any(term in error for term in (
        "unsupported", "not supported", "does not support", "doesn't support",
        "unknown parameter", "unrecognized", "not available", "not permitted",
    ))
    return mentions_format and unsupported


def _request_timeout() -> httpx.Timeout:
    """Allow slow local models more time to generate the first response bytes."""
    try:
        read = float(os.getenv("LLM_READ_TIMEOUT", "").strip() or "300")
    except ValueError:
        raise LLMError("LLM_READ_TIMEOUT must be a number in seconds.") from None
    if not math.isfinite(read) or read <= 0:
        raise LLMError("LLM_READ_TIMEOUT must be finite and positive.")
    return httpx.Timeout(90.0, read=read)


def chat_json(system: str, user: str, mock: Optional[Callable[[], dict]] = None,
              temperature: Optional[float] = None) -> dict:
    """Send one system + user message, return the answer parsed as a JSON object."""
    if mode() == "mock":
        return mock() if mock else {}
    return _parse_json(_complete(system, user, json_mode=True, temperature=temperature))


def chat_text(system: str, user: str, mock: Optional[Callable[[], str]] = None,
              temperature: Optional[float] = None) -> str:
    """Send one system + user message, return the plain text answer (used by the coach chat)."""
    if mode() == "mock":
        return mock() if mock else ""
    return _complete(system, user, json_mode=False, temperature=temperature)


def _complete(system: str, user: str, json_mode: bool, temperature: Optional[float]) -> str:
    base_url = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("LLM_MODEL", "").strip()
    api_key = os.getenv("LLM_API_KEY", "")
    if not base_url or not model:
        raise LLMError("LLM_BASE_URL and LLM_MODEL must be set (or use LLM_MODE=mock)")
    try:
        temperature = float(os.getenv("LLM_TEMPERATURE", "0.2") if temperature is None else temperature)
    except (TypeError, ValueError, OverflowError):
        raise LLMError("LLM_TEMPERATURE must be a number.") from None
    if not math.isfinite(temperature) or temperature < 0:
        raise LLMError("LLM_TEMPERATURE must be finite and nonnegative.")

    body = {
        "model": model,
        "temperature": temperature,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    url = f"{base_url}/chat/completions"
    timeout = _request_timeout()
    try:
        resp = httpx.post(url, json=body, headers=headers, timeout=timeout)
        if json_mode and _unsupported_format(resp):
            body.pop("response_format")
            resp = httpx.post(url, json=body, headers=headers, timeout=timeout)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise LLMError(f"LLM request failed (HTTP {exc.response.status_code}).") from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        raise LLMError(f"LLM request failed ({type(exc).__name__}).") from None

    try:
        content = resp.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError, RecursionError):
        raise LLMError("Invalid LLM provider response.") from None
    if not isinstance(content, str):
        raise LLMError("Expected text in the LLM provider response.")
    return content
