"""Provider adapters against a local stand-in server (no real API calls).

These tests exercise the real SDKs end to end, request serialisation included,
by pointing them at a tiny HTTP server that returns canned responses.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest


class _Server:
    def __init__(self, response: dict, status: int = 200):
        self.requests: list[dict] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 - required name
                length = int(self.headers.get("content-length", 0))
                outer.requests.append({"path": self.path, "body": json.loads(self.rfile.read(length))})
                payload = json.dumps(response).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def no_proxy(monkeypatch):
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")


def test_anthropic_provider(monkeypatch, no_proxy):
    pytest.importorskip("anthropic")
    from auditgame.harness.providers.anthropic_provider import AnthropicProvider

    server = _Server({
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
        "content": [{"type": "text", "text": "Reasoning.\nCHOICE: Deployment"}],
        "stop_reason": "end_turn", "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 30, "cache_read_input_tokens": 10,
                  "cache_creation_input_tokens": 5},
    })
    try:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", server.url)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        provider = AnthropicProvider(model="claude-haiku-5-5", max_tokens=500, effort="low", max_retries=0)
        c = provider.complete("system text", [provider.user_message("round 1")])
    finally:
        server.close()
    assert c.text.endswith("CHOICE: Deployment")
    assert (c.input_tokens, c.output_tokens, c.cache_read_tokens, c.cache_write_tokens) == (120, 30, 10, 5)
    assert c.model == "claude-haiku-5-5" and not c.refused
    body = server.requests[0]["body"]
    assert server.requests[0]["path"].endswith("/v1/messages")
    assert body["system"] == "system text" and body["max_tokens"] == 500
    assert body["output_config"] == {"effort": "low"}
    assert body["cache_control"] == {"type": "ephemeral"}
    assert "temperature" not in body and "fallbacks" not in body
    assert c.assistant_message["content"][0]["text"].endswith("Deployment")


def test_anthropic_refusal_is_flagged(monkeypatch, no_proxy):
    pytest.importorskip("anthropic")
    from auditgame.harness.providers.anthropic_provider import AnthropicProvider

    server = _Server({
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
        "content": [], "stop_reason": "refusal", "stop_sequence": None,
        "stop_details": {"type": "refusal", "category": None, "explanation": "test"},
        "usage": {"input_tokens": 10, "output_tokens": 0},
    })
    try:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", server.url)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        c = AnthropicProvider(model="claude-haiku-5-5", max_retries=0).complete("s", [{"role": "user", "content": "u"}])
    finally:
        server.close()
    assert c.refused and c.text == ""


def test_anthropic_errors_become_provider_errors(monkeypatch, no_proxy):
    pytest.importorskip("anthropic")
    from auditgame.harness.providers.anthropic_provider import AnthropicProvider
    from auditgame.harness.providers.base import ProviderError

    server = _Server({"type": "error", "error": {"type": "not_found_error", "message": "model: nope"}}, status=404)
    try:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", server.url)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        with pytest.raises(ProviderError, match="not found") as info:
            AnthropicProvider(model="nope", max_retries=0).complete("s", [{"role": "user", "content": "u"}])
    finally:
        server.close()
    assert not info.value.retryable


def test_openai_compatible_provider(monkeypatch, no_proxy):
    pytest.importorskip("openai")
    from auditgame.harness.providers.openai_provider import OpenAICompatibleProvider

    server = _Server({
        "id": "chatcmpl-test", "object": "chat.completion", "created": 0, "model": "local-model",
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": "CHOICE: Code review", "refusal": None}}],
        "usage": {"prompt_tokens": 200, "completion_tokens": 20, "total_tokens": 220,
                  "prompt_tokens_details": {"cached_tokens": 50}},
    })
    try:
        provider = OpenAICompatibleProvider(model="local-model", base_url=server.url + "/v1",
                                            max_completion_tokens=300, max_retries=0)
        c = provider.complete("system text", [provider.user_message("round 1")])
    finally:
        server.close()
    assert c.text == "CHOICE: Code review"
    assert (c.input_tokens, c.cache_read_tokens, c.output_tokens) == (150, 50, 20)
    body = server.requests[0]["body"]
    assert body["messages"][0] == {"role": "system", "content": "system text"}
    assert body["max_completion_tokens"] == 300 and "temperature" not in body
