import httpx
import pytest

from app import llm


@pytest.fixture
def provider(monkeypatch):
    """Exercise the HTTP client with local responses and no external requests."""
    monkeypatch.setenv("LLM_MODE", "real")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1/")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_READ_TIMEOUT", raising=False)
    monkeypatch.setenv("LLM_TEMPERATURE", "0.2")
    calls, replies = [], []

    def post(url, *, json, headers, timeout):
        calls.append(json.copy())
        status, data = replies.pop(0)
        return httpx.Response(status, json=data, request=httpx.Request("POST", url))

    monkeypatch.setattr(llm.httpx, "post", post)
    return calls, replies


def answer(text):
    return {"choices": [{"message": {"content": text}}]}


def test_mock_never_posts(provider, monkeypatch):
    calls, _ = provider
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("LLM_READ_TIMEOUT", "invalid")
    assert llm.chat_json("s", "u", mock=lambda: {"ok": True}) == {"ok": True}
    assert not calls


@pytest.mark.parametrize("setting, expected", [(None, 300), ("", 300), ("450.5", 450.5)])
def test_read_timeout_on_initial_request_and_format_retry(provider, monkeypatch, setting, expected):
    _, replies = provider
    replies.extend([(400, {"error": "response_format unsupported"}), (200, answer('{"ok":true}'))])
    if setting is not None:
        monkeypatch.setenv("LLM_READ_TIMEOUT", setting)
    timeouts = []
    post = llm.httpx.post

    def record_timeout(*args, **kwargs):
        timeouts.append(kwargs["timeout"])
        return post(*args, **kwargs)

    monkeypatch.setattr(llm.httpx, "post", record_timeout)
    assert llm.chat_json("s", "u") == {"ok": True}
    assert timeouts == [httpx.Timeout(90, read=expected)] * 2


@pytest.mark.parametrize("bad", ["invalid", "nan", "inf", "-1", "0"])
def test_bad_read_timeout_stops_before_http(provider, monkeypatch, bad):
    calls, _ = provider
    monkeypatch.setenv("LLM_READ_TIMEOUT", bad)
    with pytest.raises(llm.LLMError, match="LLM_READ_TIMEOUT"):
        llm.chat_json("s", "u")
    assert not calls


@pytest.mark.parametrize("error", [
    {"message": "This model does not support response_format"},
    {"param": "response_format", "code": "unsupported_parameter"},
])
def test_unsupported_format_retries_only_without_format(provider, error):
    calls, replies = provider
    replies.extend([(400, {"error": error}), (200, answer('{"ok":true}'))])
    assert llm.chat_json("rules", "task") == {"ok": True}
    first, second = calls
    assert first.pop("response_format") == {"type": "json_object"}
    assert first == second
    assert second["messages"] == [{"role": "system", "content": "rules"},
                                  {"role": "user", "content": "task"}]


@pytest.mark.parametrize("status, message", [
    (400, "Unknown model"), (400, "Invalid request length for response_format"),
    (429, "response_format is unsupported"), (500, "server failure"),
])
def test_unrelated_provider_error_does_not_retry(provider, status, message):
    calls, replies = provider
    replies.append((status, {"error": {"message": message}}))
    with pytest.raises(llm.LLMError, match=str(status)) as error:
        llm.chat_json("s", "u")
    assert len(calls) == 1
    assert message not in str(error.value)


def test_failed_format_retry_stops(provider):
    calls, replies = provider
    replies.extend([(400, {"error": "response_format unsupported"})] * 2)
    with pytest.raises(llm.LLMError, match="400"):
        llm.chat_json("s", "u")
    assert len(calls) == 2


def test_echoed_request_is_not_an_unsupported_format_error(provider):
    calls, replies = provider
    replies.append((400, {"error": {"message": "Unsupported parameter", "param": "temperature"},
                          "request": {"response_format": {"type": "json_object"}}}))
    with pytest.raises(llm.LLMError, match="400"):
        llm.chat_json("s", "u")
    assert len(calls) == 1


def test_transport_error_does_not_expose_provider_text(provider, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("PRIVATE")

    monkeypatch.setattr(llm.httpx, "post", timeout)
    with pytest.raises(llm.LLMError, match="ReadTimeout") as error:
        llm.chat_json("s", "u")
    assert "PRIVATE" not in str(error.value)


@pytest.mark.parametrize("response", [
    None, {"choices": None}, {"choices": []}, {"choices": [None]},
    {"choices": [{"message": None}]}, answer(["PRIVATE"]), answer(None),
])
def test_malformed_provider_response_is_controlled(provider, response):
    _, replies = provider
    replies.append((200, response))
    with pytest.raises(llm.LLMError) as error:
        llm.chat_json("s", "u")
    assert "PRIVATE" not in str(error.value)


@pytest.mark.parametrize("bad", ["invalid", "nan", "inf", "-1"])
def test_bad_temperature_stops_before_http(provider, monkeypatch, bad):
    calls, _ = provider
    monkeypatch.setenv("LLM_TEMPERATURE", bad)
    with pytest.raises(llm.LLMError):
        llm.chat_json("s", "u")
    assert not calls


def test_one_json_object_inside_prose():
    assert llm._parse_json('OK {"nested":[{"s":"}"}]} done') == {"nested": [{"s": "}"}]}


@pytest.mark.parametrize("text", [
    "PRIVATE", '{"a":', '[{"a": 1}]', 'Here is [{"a": 1}]',
    '{"a": 1} {"b": 2}', '```json\n{}\n```\n```json\n{}\n```',
])
def test_reject_unreadable_or_ambiguous_model_text(text):
    with pytest.raises(llm.LLMOutputError) as error:
        llm._parse_json(text)
    assert "PRIVATE" not in str(error.value)
