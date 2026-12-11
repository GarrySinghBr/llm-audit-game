"""Claude models through the official Anthropic Python SDK (``pip install anthropic``).

Credentials are resolved by the SDK: ``ANTHROPIC_API_KEY`` in the environment, or a
profile created with ``ant auth login``.

Notes for experiments:

* Current Claude models no longer accept ``temperature``; repeated episodes with
  different seeds are the way to measure variability.
* Server-side refusal fallbacks are *off* by default: a fallback would silently
  answer with a different model and contaminate per-model results. Refusals are
  recorded instead (``stop_reason == "refusal"``).
* The model id reported by the API is logged on every round, so model updates
  behind an alias are visible in the data.
"""
from __future__ import annotations

import time
from typing import Any

from auditgame.harness.providers.base import Completion, ProviderError


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, model: str, max_tokens: int = 16000, effort: str | None = None,
                 thinking: str = "default", prompt_caching: bool = True,
                 timeout_s: float = 600.0, max_retries: int = 4, **unused: Any):
        if unused:
            raise ValueError(f"unknown settings for the anthropic provider: {sorted(unused)}")
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise ImportError("install the Anthropic SDK first: pip install anthropic") from exc
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(timeout=timeout_s, max_retries=max_retries)
        self.model = model
        self.max_tokens = int(max_tokens)
        self.effort = effort
        self.thinking = thinking
        self.prompt_caching = prompt_caching

    def user_message(self, text: str) -> dict[str, Any]:
        return {"role": "user", "content": text}

    def request_fingerprint(self) -> dict[str, Any]:
        return {"provider": self.name, "model": self.model, "max_tokens": self.max_tokens,
                "effort": self.effort, "thinking": self.thinking}

    def complete(self, system: str, messages: list[dict[str, Any]]) -> Completion:
        anthropic = self._anthropic
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": messages,
        }
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        if self.thinking == "adaptive":
            kwargs["thinking"] = {"type": "adaptive"}
        if self.prompt_caching:
            kwargs["cache_control"] = {"type": "ephemeral"}
        start = time.monotonic()
        try:
            response = self.client.messages.create(**kwargs)
        except anthropic.NotFoundError as exc:
            raise ProviderError(f"model or endpoint not found ({self.model}): {exc}") from exc
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            raise ProviderError(f"authentication failed: {exc}") from exc
        except anthropic.BadRequestError as exc:
            raise ProviderError(f"request rejected: {exc}") from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError(f"still rate limited after retries: {exc}", retryable=True) from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"API error {exc.status_code}: {exc}", retryable=exc.status_code >= 500) from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError(f"network error: {exc}", retryable=True) from exc
        latency = time.monotonic() - start

        text = "".join(block.text for block in response.content if block.type == "text")
        usage = response.usage
        return Completion(
            text=text,
            input_tokens=usage.input_tokens or 0,
            output_tokens=usage.output_tokens or 0,
            cache_read_tokens=usage.cache_read_input_tokens or 0,
            cache_write_tokens=usage.cache_creation_input_tokens or 0,
            stop_reason=response.stop_reason,
            refused=response.stop_reason == "refusal",
            model=response.model,
            request_id=getattr(response, "_request_id", None),
            latency_s=latency,
            # replay the full content (thinking blocks included) in chat mode
            assistant_message={"role": "assistant", "content": [b.to_dict() for b in response.content]},
            extra={"stop_details": response.stop_details.to_dict() if getattr(response, "stop_details", None) else None},
        )
