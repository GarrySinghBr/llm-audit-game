"""Milestone 1b: the defender's optimal commitment (to be written by the project author).

The defender commits to a coverage vector ``c`` (probability of auditing each
target). The attacker observes ``c`` and attacks the target that maximises its
expected payoff. The defender wants the ``c`` that maximises its own expected
payoff given that response: the strong Stackelberg equilibrium.

The standard way to compute it is "one LP per attacker choice" (Conitzer and
Sandholm 2006; compact security-game form in Kiekintveld et al. 2009): for each
target t, solve an LP that assumes t is the attacker's best response, then keep the
best feasible solution. See ``docs/literature/`` for the papers.

This file is intentionally left as a stub. The experiment harness calls
``solve_commitment`` through ``auditgame.plans.StackelbergPlan`` and checks the
result with ``auditgame.game.validate_coverage``.
"""
from __future__ import annotations

import numpy as np

from auditgame.game import AuditGame


def solve_commitment(game: AuditGame) -> np.ndarray:
    """Return the defender's optimal coverage vector for ``game``.

    Contract the harness relies on:

    * returns a float array of shape ``(game.n,)``;
    * every entry is in ``[0, 1]`` and the entries sum to at most ``game.budget``;
    * ties in the attacker's best response are broken in the defender's favour
      (the strong Stackelberg convention).
    """
    raise NotImplementedError(
        "solve_commitment is a milestone for the project author: one LP per target "
        "(see the module docstring)."
    )
