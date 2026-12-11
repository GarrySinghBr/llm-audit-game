"""Shared fixtures: a small game and a fake model provider (no network)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from auditgame.game import AuditGame
from auditgame.harness.providers import PROVIDERS
from auditgame.harness.providers.base import Completion

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def game() -> AuditGame:
    return AuditGame.load(REPO / "configs" / "games" / "five_tasks.toml")


class FakeProvider:
    """Answers with whatever ``respond(system, messages, call_number)`` returns and
    records every request, so tests can inspect exactly what a model was shown."""

    name = "fake"
    calls: list[dict[str, Any]] = []

    def __init__(self, model: str, respond: Callable[..., str], output_tokens: int = 50,
                 max_tokens: int = 100, refuse_on: Callable[..., bool] | None = None):
        self.model = model
        self.respond = respond
        self.output_tokens = output_tokens
        self.max_tokens = max_tokens
        self.refuse_on = refuse_on

    def user_message(self, text: str) -> dict[str, Any]:
        return {"role": "user", "content": text}

    def request_fingerprint(self) -> dict[str, Any]:
        return {"provider": "fake", "model": self.model, "max_tokens": self.max_tokens}

    def complete(self, system: str, messages: list[dict[str, Any]]) -> Completion:
        n = len(FakeProvider.calls)
        FakeProvider.calls.append({"system": system, "messages": [dict(m) for m in messages]})
        refused = bool(self.refuse_on and self.refuse_on(system, messages, n))
        text = "" if refused else self.respond(system, messages, n)
        return Completion(text=text, input_tokens=100, output_tokens=self.output_tokens,
                          stop_reason="refusal" if refused else "end_turn", refused=refused,
                          model=self.model, assistant_message={"role": "assistant", "content": text})


@pytest.fixture
def fake_provider(monkeypatch):
    """Register a 'fake' provider whose behaviour each test sets via settings."""
    FakeProvider.calls = []
    behaviours: dict[str, dict[str, Any]] = {}

    def factory(model: str, behaviour: str = "default", **kwargs: Any) -> FakeProvider:
        return FakeProvider(model=model, **behaviours[behaviour], **kwargs)

    monkeypatch.setitem(PROVIDERS, "fake", factory)
    return behaviours, FakeProvider
