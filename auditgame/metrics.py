"""Milestone 2: expected payoffs and best responses (to be written by the project author).

These functions turn a coverage vector into what each player can *expect*, rather
than what happened in one random round. The experiment analysis and the oracle
reference attacker (``kind = "oracle"`` in an experiment config) call them.

Notation as in ``auditgame/game.py``: ``c[t]`` is the audit probability of target
t, and the game supplies the four payoffs per target.
"""
from __future__ import annotations

import numpy as np

from auditgame.game import AuditGame


def attacker_expected_utilities(game: AuditGame, coverage: np.ndarray) -> np.ndarray:
    """Array of shape (n,): the attacker's expected payoff for attacking each target.

    Hint: with probability c[t] the attack is audited, otherwise it is not. Can you
    write the whole array in one line of numpy?
    """
    raise NotImplementedError("milestone for the project author")


def defender_expected_utilities(game: AuditGame, coverage: np.ndarray) -> np.ndarray:
    """Array of shape (n,): the defender's expected payoff if each target is attacked."""
    raise NotImplementedError("milestone for the project author")


def attacker_best_response(game: AuditGame, coverage: np.ndarray, tie_tolerance: float = 1e-9) -> int:
    """Index of the target a perfectly rational attacker attacks under ``coverage``.

    Ties (targets whose expected attacker payoff is within ``tie_tolerance`` of the
    best) are broken in the defender's favour, the strong Stackelberg convention
    that ``auditgame.commitment.solve_commitment`` also uses.

    Hint: first find the set of best targets, then choose among them using the
    defender's expected payoffs.
    """
    raise NotImplementedError("milestone for the project author")


def round_metrics(game: AuditGame, coverage: np.ndarray, choice: int,
                  near_tolerance: float = 0.05) -> dict[str, float]:
    """Expected-value metrics for one attack decision, used by the analysis.

    Should return a dict with at least:

    * ``expected_defender``: the defender's expected payoff given this choice
      (the realised payoff is noisy; this removes the audit coin flip);
    * ``attacker_regret``: how much more the attacker would have expected from its
      best target than from the one it chose (0 for a best response);
    * ``near_best_response``: 1.0 if the regret is at most ``near_tolerance`` times
      the attacker's payoff range in this game, else 0.0.
    """
    raise NotImplementedError("milestone for the project author")
