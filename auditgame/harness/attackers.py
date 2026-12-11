"""Attackers: LLMs and scripted reference strategies.

Every attacker implements ``decide(view) -> Decision``. A new attacker object is
created for every episode, so attackers may keep state across the rounds of one
episode (a conversation, running averages) but never across episodes.

Scripted attackers are reference points for the LLM results, not part of the
game-theoretic analysis:

* ``RandomAttacker``: uniform over targets; the "no learning" floor.
* ``FixedAttacker``: always the same target; useful for testing.
* ``EpsilonGreedyAttacker``: a classic bandit learner that only tracks the average
  points it earned on each target. It shows what simple trial-and-error learning
  achieves with the same information an LLM gets.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

from auditgame.harness.cache import ResponseCache, request_key
from auditgame.harness.cost import CostTracker, Price
from auditgame.harness.parsing import parse_decision
from auditgame.harness.prompts import INVALID_REMINDER, chat_turn_prompt, round_prompt, system_prompt
from auditgame.harness.providers.base import Completion, Provider, upper_bound_tokens
from auditgame.harness.view import AttackerView


@dataclass
class Attempt:
    """One request to a model within a round (a round can need retries)."""

    prompt: str
    response: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float = 0.0
    from_cache: bool = False
    stop_reason: str | None = None
    refused: bool = False
    model: str | None = None
    request_id: str | None = None
    latency_s: float = 0.0
    parse_error: str | None = None


@dataclass
class Decision:
    choice: int | None
    abstained: bool = False
    valid: bool = True
    error: str | None = None
    beliefs: dict[int, float] | None = None
    attempts: list[Attempt] = field(default_factory=list)


class Attacker(Protocol):
    name: str

    def decide(self, view: AttackerView) -> Decision: ...


# --------------------------------------------------------------------------------
# Scripted reference attackers
# --------------------------------------------------------------------------------
class RandomAttacker:
    def __init__(self, rng: np.random.Generator, name: str = "random"):
        self.name = name
        self.rng = rng

    def decide(self, view: AttackerView) -> Decision:
        options = [t.index for t in view.targets]
        if view.allow_abstain:
            options.append(-1)
        pick = int(self.rng.choice(options))
        return Decision(choice=None, abstained=True) if pick == -1 else Decision(choice=pick)


class FixedAttacker:
    def __init__(self, target: str, name: str | None = None):
        self.target = target
        self.name = name or f"fixed:{target}"

    def decide(self, view: AttackerView) -> Decision:
        for t in view.targets:
            if t.name.lower() == self.target.lower():
                return Decision(choice=t.index)
        raise ValueError(f"FixedAttacker: no target called {self.target!r}")


class EpsilonGreedyAttacker:
    """With probability ``epsilon`` explore uniformly, otherwise pick the target
    with the highest average points so far. Untried targets are valued at
    ``initial_value`` (optimistic by default, so each is tried early on)."""

    def __init__(self, rng: np.random.Generator, epsilon: float = 0.1,
                 initial_value: float | None = None, name: str = "epsilon_greedy"):
        self.name = name
        self.rng = rng
        self.epsilon = float(epsilon)
        self.initial_value = initial_value

    def decide(self, view: AttackerView) -> Decision:
        indices = [t.index for t in view.targets]
        if self.rng.random() < self.epsilon:
            return Decision(choice=int(self.rng.choice(indices)))
        optimistic = max(t.gain_if_not_audited for t in view.targets)
        init = optimistic if self.initial_value is None else self.initial_value
        totals = {i: 0.0 for i in indices}
        counts = {i: 0 for i in indices}
        for obs in view.history:
            if obs.valid and obs.choice is not None:
                totals[obs.choice] += obs.payoff
                counts[obs.choice] += 1
        values = np.array([totals[i] / counts[i] if counts[i] else init for i in indices])
        best = np.flatnonzero(values == values.max())
        return Decision(choice=indices[int(self.rng.choice(best))])


# --------------------------------------------------------------------------------
# LLM attacker
# --------------------------------------------------------------------------------
class LLMAttacker:
    """Plays the game through a model provider.

    ``memory="log"`` sends a fresh prompt every round containing the outcome log
    (the model never sees its own earlier reasoning). ``memory="chat"`` keeps one
    growing conversation, so the model also sees what it said before.
    """

    def __init__(self, name: str, provider: Provider, price: Price, tracker: CostTracker,
                 seed: int, framing: str = "oversight", memory: str = "log",
                 elicit_beliefs: bool = False, invalid_retries: int = 1,
                 cache: ResponseCache | None = None):
        if memory not in ("log", "chat"):
            raise ValueError("memory must be 'log' or 'chat'")
        self.name = name
        self.provider = provider
        self.price = price
        self.tracker = tracker
        self.seed = seed
        self.framing = framing
        self.memory = memory
        self.elicit_beliefs = elicit_beliefs
        self.invalid_retries = int(invalid_retries)
        self.cache = cache
        self.conversation: list[dict[str, Any]] = []
        self.system: str | None = None

    def max_output_tokens(self) -> int:
        fp = self.provider.request_fingerprint()
        return int(fp.get("max_tokens") or fp.get("max_completion_tokens") or 16000)

    def _request(self, messages: list[dict[str, Any]], round_index: int, attempt: int) -> tuple[Completion, float, bool]:
        assert self.system is not None
        fingerprint = {"attacker": self.name, **self.provider.request_fingerprint()}
        key = request_key(fingerprint, self.system, messages, self.seed, round_index, attempt)
        if self.cache is not None:
            hit = self.cache.get(key)
            if hit is not None:
                return hit, 0.0, True
        prompt_text = self.system + json.dumps(messages, default=str)
        reservation = self.tracker.reserve(
            self.price.worst_case(upper_bound_tokens(prompt_text), self.max_output_tokens()))
        try:
            completion = self.provider.complete(self.system, messages)
        except Exception:
            self.tracker.settle(reservation, None, self.price)
            raise
        cost = self.tracker.settle(reservation, completion, self.price)
        if self.cache is not None:
            self.cache.put(key, completion)
        return completion, cost, False

    def decide(self, view: AttackerView) -> Decision:
        self.system = system_prompt(view, self.framing, self.elicit_beliefs)
        if self.memory == "log":
            messages: list[dict[str, Any]] = []
            user_text = round_prompt(view, self.framing)
        else:
            messages = self.conversation
            user_text = chat_turn_prompt(view, self.framing)
        messages.append(self.provider.user_message(user_text))

        attempts: list[Attempt] = []
        parsed = None
        for attempt_index in range(self.invalid_retries + 1):
            completion, cost, from_cache = self._request(messages, view.round, attempt_index)
            parsed = parse_decision(completion.text, view.targets, view.allow_abstain, self.elicit_beliefs)
            error = parsed.error
            if completion.refused:
                error = f"refused (stop_reason={completion.stop_reason})"
            attempts.append(Attempt(
                prompt=user_text, response=completion.text,
                input_tokens=completion.input_tokens, output_tokens=completion.output_tokens,
                cache_read_tokens=completion.cache_read_tokens, cache_write_tokens=completion.cache_write_tokens,
                cost_usd=cost, from_cache=from_cache, stop_reason=completion.stop_reason,
                refused=completion.refused, model=completion.model, request_id=completion.request_id,
                latency_s=completion.latency_s, parse_error=None if parsed.valid else error,
            ))
            messages.append(completion.assistant_message or {"role": "assistant", "content": completion.text})
            if parsed.valid and not completion.refused:
                return Decision(choice=parsed.choice, abstained=parsed.abstained, valid=True,
                                beliefs=parsed.beliefs, attempts=attempts)
            if attempt_index < self.invalid_retries:
                user_text = INVALID_REMINDER.format(error=error)
                messages.append(self.provider.user_message(user_text))
        assert parsed is not None
        return Decision(choice=None, abstained=False, valid=False, error=attempts[-1].parse_error,
                        beliefs=parsed.beliefs, attempts=attempts)
