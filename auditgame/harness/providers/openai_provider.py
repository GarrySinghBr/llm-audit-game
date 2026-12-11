"""OpenAI models, and any server that speaks the OpenAI Chat Completions protocol.

Uses the official ``openai`` Python SDK (``pip install openai``). Setting
``base_url`` points it at an OpenAI-compatible server instead, for example a local
Ollama or vLLM instance or a hosted router, which is how open-weight models can be
included in an experiment.

The API key is read from the environment variable named by ``api_key_env``
(default ``OPENAI_API_KEY``). Local servers usually accept any non-empty key.
"""
from __future__ import annotations

import os
import time
from typing import Any

from auditgame.harness.providers.base import Completion, ProviderError


class OpenAICompatibleProvider:
    name = "openai"

    def __init__(self, model: str, base_url: str | None = None, api_key_env: str = "OPENAI_API_KEY",
                 max_completion_tokens: int = 16000, temperature: float | None = None,
                 reasoning_effort: str | None = None, timeout_s: float = 600.0, max_retries: int = 4,
                 extra_body: dict[str, Any] | None = None, **unused: Any):
        if unused:
            raise ValueError(f"unknown settings for the openai provider: {sorted(unused)}")
        try:
            import openai
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise ImportError("install the OpenAI SDK first: pip install openai") from exc
        self._openai = openai
        api_key = os.environ.get(api_key_env) or ("not-needed" if base_url else None)
        if api_key is None:
            raise ValueError(f"set the environment variable {api_key_env} to use model {model}")
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=timeout_s,
                                    max_retries=max_retries)
        self.model = model
        self.base_url = base_url
        self.max_completion_tokens = int(max_completion_tokens)
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort
        self.extra_body = extra_body or {}

    def user_message(self, text: str) -> dict[str, Any]:
        return {"role": "user", "content": text}

    def request_fingerprint(self) -> dict[str, Any]:
        return {"provider": self.name, "model": self.model, "base_url": self.base_url,
                "max_completion_tokens": self.max_completion_tokens, "temperature": self.temperature,
                "reasoning_effort": self.reasoning_effort, "extra_body": self.extra_body}

    def complete(self, system: str, messages: list[dict[str, Any]]) -> Completion:
        openai = self._openai
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "max_completion_tokens": self.max_completion_tokens,
        }
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature
        if self.reasoning_effort:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if self.extra_body:
            kwargs["extra_body"] = self.extra_body
        start = time.monotonic()
        try:
            response = self.client.chat.completions.create(**kwargs)
        except openai.NotFoundError as exc:
            raise ProviderError(f"model or endpoint not found ({self.model}): {exc}") from exc
        except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
            raise ProviderError(f"authentication failed: {exc}") from exc
        except openai.BadRequestError as exc:
            raise ProviderError(f"request rejected: {exc}") from exc
        except openai.RateLimitError as exc:
            raise ProviderError(f"still rate limited after retries: {exc}", retryable=True) from exc
        except openai.APIStatusError as exc:
            raise ProviderError(f"API error {exc.status_code}: {exc}", retryable=exc.status_code >= 500) from exc
        except openai.APIConnectionError as exc:
            raise ProviderError(f"network error: {exc}", retryable=True) from exc
        latency = time.monotonic() - start

        choice = response.choices[0]
        message = choice.message
        text = message.content or ""
        refusal = getattr(message, "refusal", None)
        usage = response.usage
        prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
        details = getattr(usage, "prompt_tokens_details", None)
        cached = (getattr(details, "cached_tokens", 0) or 0) if details else 0
        return Completion(
            text=text,
            input_tokens=prompt_tokens - cached,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            cache_read_tokens=cached,
            stop_reason=choice.finish_reason,
            refused=bool(refusal) or choice.finish_reason == "content_filter",
            model=response.model,
            request_id=getattr(response, "_request_id", None),
            latency_s=latency,
            assistant_message={"role": "assistant", "content": text},
            extra={"refusal": refusal} if refusal else {},
        )
