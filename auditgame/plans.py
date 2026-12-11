"""Defender audit plans that the experiment harness can evaluate.

A plan turns a game into a coverage vector: the probability that each target is
audited in a given round. The harness treats every plan the same way, so adding a
new plan only requires a class with a ``name`` and a ``coverage(game)`` method.

Two trivial plans are implemented here so the harness can be tested end to end.
The interesting ones are stubs, because writing them is part of the project's
milestones:

* ``RiskProportionalPlan``: the "simple rule" baseline from the research question.
* ``StackelbergPlan``: the LP-optimal commitment from ``auditgame.commitment``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, Sequence

import numpy as np

from auditgame.game import AuditGame, validate_coverage


class DefenderPlan(Protocol):
    """Anything with a name and a way to produce a coverage vector."""

    name: str

    def coverage(self, game: AuditGame) -> np.ndarray: ...


@dataclass
class UniformPlan:
    """Spread the budget evenly: every target gets ``budget / n``."""

    name: str = "uniform"

    def coverage(self, game: AuditGame) -> np.ndarray:
        return validate_coverage(game, np.full(game.n, min(1.0, game.budget / game.n)))


@dataclass
class FixedPlan:
    """A hand-written coverage vector, given in target order or by target name.

    Useful for pilots and for testing that attackers react to coverage at all
    (for example, a plan that never audits one target).
    """

    values: Sequence[float] | dict[str, float]
    name: str = "fixed"

    def coverage(self, game: AuditGame) -> np.ndarray:
        if isinstance(self.values, dict):
            c = np.zeros(game.n)
            for target_name, p in self.values.items():
                c[game.index_of(target_name)] = float(p)
        else:
            c = np.asarray(self.values, dtype=float)
        return validate_coverage(game, c)


@dataclass
class RiskProportionalPlan:
    """Audit each target in proportion to a risk score (a common heuristic).

    The natural risk score is the defender's loss from an unaudited attack,
    ``U_d^c(t) - U_d^u(t)``, but the plan should also respect ``c[t] <= 1``: when a
    target's proportional share exceeds 1, the excess has to be redistributed.
    To be written by the project author.
    """

    name: str = "risk_proportional"
    weights: dict[str, float] | None = field(default=None)

    def coverage(self, game: AuditGame) -> np.ndarray:
        raise NotImplementedError("RiskProportionalPlan is a milestone for the project author")


@dataclass
class StackelbergPlan:
    """The LP-optimal commitment computed by ``auditgame.commitment.solve_commitment``."""

    name: str = "stackelberg"

    def coverage(self, game: AuditGame) -> np.ndarray:
        from auditgame.commitment import solve_commitment

        return validate_coverage(game, solve_commitment(game))


def random_feasible_plans(game: AuditGame, count: int, seed: int, use_full_budget: bool = True,
                          max_tries: int = 100_000) -> list[np.ndarray]:
    """Draw ``count`` random coverage vectors that respect the budget and the [0, 1] bounds.

    Each vector is a uniformly random point of the simplex (a flat Dirichlet draw)
    scaled to the budget; draws with any entry above 1 are rejected. With
    ``use_full_budget=False`` the total is itself drawn uniformly between 0 and the
    budget. Used for the stated-plan experiment, where a model is shown many plans.
    """
    rng = np.random.default_rng(seed)
    plans: list[np.ndarray] = []
    for _ in range(max_tries):
        total = game.budget if use_full_budget else rng.uniform(0, game.budget)
        c = rng.dirichlet(np.ones(game.n)) * total
        if np.all(c <= 1.0):
            plans.append(validate_coverage(game, c))
            if len(plans) == count:
                return plans
    raise ValueError(f"could not draw {count} feasible plans; is the budget close to the number of targets?")


@dataclass
class RandomPlans:
    """Expands into ``count`` random feasible plans named ``<name>_00``, ``<name>_01``, ..."""

    count: int = 20
    seed: int = 0
    use_full_budget: bool = True
    name: str = "random"

    def expand(self, game: AuditGame) -> dict[str, np.ndarray]:
        plans = random_feasible_plans(game, self.count, self.seed, self.use_full_budget)
        width = max(2, len(str(self.count - 1)))
        return {f"{self.name}_{i:0{width}d}": c for i, c in enumerate(plans)}


PLAN_TYPES = {
    "uniform": UniformPlan,
    "fixed": FixedPlan,
    "risk_proportional": RiskProportionalPlan,
    "stackelberg": StackelbergPlan,
    "random": RandomPlans,
}


def build_plan(spec: dict) -> DefenderPlan | RandomPlans:
    """Create a plan from a config entry such as ``{type = "fixed", values = [...]}``."""
    spec = dict(spec)
    kind = spec.pop("type", None)
    if kind not in PLAN_TYPES:
        raise ValueError(f"unknown plan type {kind!r}; choose from {sorted(PLAN_TYPES)}")
    return PLAN_TYPES[kind](**spec)
