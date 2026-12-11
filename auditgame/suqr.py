"""Milestone 3: the SUQR attacker model (to be written by the project author).

Subjective Utility Quantal Response (Nguyen et al., AAAI 2013) models a boundedly
rational attacker. Each target gets a subjective utility

    SU(t) = w1 * c[t] + w2 * R[t] + w3 * P[t]

where c[t] is the audit probability, R[t] the attacker's payoff if not audited and
P[t] its payoff if audited. The attacker picks target t with probability
proportional to exp(SU(t)). The weights are fitted by maximum likelihood.

The experiment harness produces choice data in exactly the shape these functions
need: see ``auditgame.harness.analysis.choice_dataset``. Note that a *learning*
attacker never sees c[t]; whether to fit SUQR on the true coverage or on the
attacker's empirical audit rates is one of the modelling questions of the project.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from auditgame.game import AuditGame


@dataclass(frozen=True)
class SUQRWeights:
    w_coverage: float
    w_reward: float
    w_penalty: float


def suqr_probabilities(game: AuditGame, coverage: np.ndarray, weights: SUQRWeights) -> np.ndarray:
    """Probability that a SUQR attacker picks each target under ``coverage``."""
    raise NotImplementedError("suqr_probabilities is a milestone for the project author")


def fit_suqr(coverage: np.ndarray, rewards: np.ndarray, penalties: np.ndarray,
             choices: np.ndarray) -> SUQRWeights:
    """Maximum-likelihood SUQR weights.

    Arguments are arrays with one row per observed decision:
    ``coverage``, ``rewards`` and ``penalties`` have shape (N, n_targets) and
    ``choices`` has shape (N,) with the index of the chosen target.
    """
    raise NotImplementedError("fit_suqr is a milestone for the project author")
