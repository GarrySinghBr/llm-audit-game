"""Turning a coverage vector into concrete audits, round by round.

A coverage vector only says how likely each target is to be audited. In a run we
need actual audit decisions. Two samplers are provided:

``independent``
    Each target is audited independently with probability ``c[t]``. The number of
    audits per round varies; it equals the budget only on average. Simple, and
    enough when the attacker only learns about the target it chose.

``comb``
    Systematic ("comb") sampling: lay the coverage probabilities end to end on a
    line, drop a comb with teeth one unit apart at a random offset, and audit every
    target a tooth lands on. Each target is still audited with probability exactly
    ``c[t]``, but every round uses ``floor(sum c)`` or ``ceil(sum c)`` audits, which
    is how a real team with a fixed number of auditors would behave.

Both samplers draw their random numbers from the episode seed alone, never from
the plan. Two plans evaluated with the same seed therefore share the same random
numbers (common random numbers), which makes paired comparisons between plans
much less noisy.
"""
from __future__ import annotations

import numpy as np

SAMPLERS = ("independent", "comb")

# Separate random streams derived from one episode seed.
STREAM_AUDITS = 1
STREAM_ORDER = 2
STREAM_ATTACKER = 3


def episode_rng(seed: int, stream: int) -> np.random.Generator:
    return np.random.default_rng([int(seed), int(stream)])


def draw_audits(coverage: np.ndarray, rounds: int, seed: int, sampler: str = "comb") -> np.ndarray:
    """Return a boolean matrix ``audited[round, target]`` for one episode."""
    c = np.asarray(coverage, dtype=float)
    if sampler not in SAMPLERS:
        raise ValueError(f"unknown sampler {sampler!r}; choose from {SAMPLERS}")
    rng = episode_rng(seed, STREAM_AUDITS)
    if sampler == "independent":
        uniforms = rng.random((rounds, c.size))
        return uniforms < c[None, :]

    # comb sampling
    offsets = rng.random(rounds)
    upper = np.cumsum(c)
    lower = upper - c
    total = upper[-1] if c.size else 0.0
    audited = np.zeros((rounds, c.size), dtype=bool)
    for r, u in enumerate(offsets):
        teeth = np.arange(u, total, 1.0)
        if teeth.size == 0:
            continue
        # a target is audited if some tooth lies in [lower, upper)
        idx = np.searchsorted(teeth, lower, side="left")
        hit = (idx < teeth.size) & (teeth[np.minimum(idx, teeth.size - 1)] < upper)
        audited[r] = hit & (c > 0)
    return audited


def target_order(n: int, seed: int, shuffle: bool) -> list[int]:
    """Order in which targets are listed to the attacker for this episode."""
    if not shuffle:
        return list(range(n))
    return [int(i) for i in episode_rng(seed, STREAM_ORDER).permutation(n)]
