"""Common interface for model providers.

A provider sends one request (a system prompt plus a list of messages) to a model
and returns a ``Completion`` with the text and the token counts needed for cost
accounting. Providers know nothing about the game; ``LLMAttacker`` builds the
prompts and parses the answers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Completion:
    text: str
    input_tokens: int = 0  # uncached input tokens
    output_tokens: int = 0  # includes any reasoning / thinking tokens
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    stop_reason: str | None = None
    refused: bool = False
    model: str | None = None  # model id as reported by the API
    request_id: str | None = None
    latency_s: float = 0.0
    # The assistant turn in the provider's own message format, so a multi-turn
    # conversation can be replayed exactly (including thinking blocks).
    assistant_message: dict[str, Any] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)


class ProviderError(RuntimeError):
    """A request failed after the SDK's own retries. ``retryable`` hints whether a
    later attempt could succeed (rate limits, overload, network) or not (bad model
    id, authentication)."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class Provider(Protocol):
    name: str  # provider family, e.g. "anthropic"
    model: str

    def complete(self, system: str, messages: list[dict[str, Any]]) -> Completion: ...

    def user_message(self, text: str) -> dict[str, Any]: ...

    def request_fingerprint(self) -> dict[str, Any]:
        """Settings that affect the response (used for caching and the manifest)."""
        ...


def estimate_tokens(text: str) -> int:
    """Rough token count (about four characters per token for English text).

    Used only for dry runs and pre-run cost estimates, never for billing.
    """
    return max(1, len(text) // 4)


def upper_bound_tokens(text: str) -> int:
    """A deliberately generous token count (two characters per token, plus slack)
    used when reserving budget, so that the reservation is not an underestimate."""
    return len(text) // 2 + 64
