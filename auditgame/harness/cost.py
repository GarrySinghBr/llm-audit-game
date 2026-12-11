"""Pricing and a spending limit that is never exceeded.

Prices live in ``configs/pricing.toml`` (US dollars per million tokens) and can be
overridden per attacker in an experiment config. They change over time, so check
them against the provider's pricing page before a large run; every run records the
prices it used in its manifest.

``CostTracker`` enforces the budget with reservations: before a request is sent,
the worst-case cost of that request (full prompt plus ``max_tokens`` of output) is
reserved; afterwards the reservation is replaced by the actual cost. A request is
only sent if the reservation fits, so the total spent can never pass the budget,
even with many requests in flight at once.
"""
from __future__ import annotations

import threading
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from auditgame.harness.providers.base import Completion


@dataclass(frozen=True)
class Price:
    """US dollars per million tokens."""

    input: float
    output: float
    cache_read: float | None = None  # default: 10% of input
    cache_write: float | None = None  # default: 125% of input (5-minute cache)

    def cost(self, c: Completion) -> float:
        cache_read = self.cache_read if self.cache_read is not None else 0.1 * self.input
        cache_write = self.cache_write if self.cache_write is not None else 1.25 * self.input
        return (c.input_tokens * self.input + c.output_tokens * self.output
                + c.cache_read_tokens * cache_read + c.cache_write_tokens * cache_write) / 1e6

    def worst_case(self, input_tokens: int, max_output_tokens: int) -> float:
        cache_write = self.cache_write if self.cache_write is not None else 1.25 * self.input
        return (input_tokens * max(self.input, cache_write) + max_output_tokens * self.output) / 1e6


class PricingTable:
    def __init__(self, prices: dict[str, Price], meta: dict[str, Any] | None = None):
        self.prices = prices
        self.meta = meta or {}

    @classmethod
    def load(cls, path: str | Path) -> "PricingTable":
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
        meta = data.pop("meta", {})
        prices = {}
        for model, p in data.get("models", {}).items():
            prices[model] = Price(**p)
        return cls(prices, meta)

    def get(self, model: str, override: dict[str, float] | None = None) -> Price | None:
        if override:
            return Price(**override)
        return self.prices.get(model)


class BudgetExceeded(RuntimeError):
    pass


class CostTracker:
    def __init__(self, budget_usd: float):
        self.budget_usd = float(budget_usd)
        self.spent_usd = 0.0
        self.reserved_usd = 0.0
        self.requests = 0
        self.tokens = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
        self._lock = threading.Lock()

    def reserve(self, amount: float) -> float:
        with self._lock:
            if self.spent_usd + self.reserved_usd + amount > self.budget_usd:
                raise BudgetExceeded(
                    f"budget of ${self.budget_usd:.2f} reached (spent ${self.spent_usd:.4f}, "
                    f"reserved ${self.reserved_usd:.4f}, next request up to ${amount:.4f})"
                )
            self.reserved_usd += amount
            return amount

    def settle(self, reservation: float, completion: Completion | None, price: Price) -> float:
        cost = price.cost(completion) if completion is not None else 0.0
        with self._lock:
            self.reserved_usd -= reservation
            self.spent_usd += cost
            if completion is not None:
                self.requests += 1
                self.tokens["input"] += completion.input_tokens
                self.tokens["output"] += completion.output_tokens
                self.tokens["cache_read"] += completion.cache_read_tokens
                self.tokens["cache_write"] += completion.cache_write_tokens
        return cost

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {"budget_usd": self.budget_usd, "spent_usd": round(self.spent_usd, 6),
                    "requests": self.requests, "tokens": dict(self.tokens)}
