"""Model providers. Add a new one by implementing ``providers.base.Provider`` and
registering a factory in ``PROVIDERS``."""
from __future__ import annotations

from typing import Any, Callable

from auditgame.harness.providers.base import Completion, Provider, ProviderError


def _anthropic(**kwargs: Any) -> Provider:
    from auditgame.harness.providers.anthropic_provider import AnthropicProvider

    return AnthropicProvider(**kwargs)


def _openai(**kwargs: Any) -> Provider:
    from auditgame.harness.providers.openai_provider import OpenAICompatibleProvider

    return OpenAICompatibleProvider(**kwargs)


PROVIDERS: dict[str, Callable[..., Provider]] = {
    "anthropic": _anthropic,
    "openai": _openai,
}

__all__ = ["Completion", "Provider", "ProviderError", "PROVIDERS"]
