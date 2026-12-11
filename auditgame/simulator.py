"""Milestone 2: from task-type parameters to an audit game (to be written by the project author).

``data/task_types.yaml`` describes each task type by its damage, attack success
probability, audit detection probability and other quantities, each with low,
central and high values. ``docs/task-type-parameters.md`` (Section 3) discusses
how these could become the four payoffs per target that ``AuditGame`` needs. That
mapping is a modelling choice, which is why it is a milestone rather than plumbing.

Once written, the experiment harness can use the result directly: save it with
``write_game_toml`` and point an experiment's ``game`` at the file.
"""
from __future__ import annotations

from pathlib import Path

from auditgame.game import AuditGame


def game_from_parameters(path: str | Path = "data/task_types.yaml", variant: str = "central",
                         penalty: float = 50.0, budget: float = 2.0) -> AuditGame:
    """Build an ``AuditGame`` from the task-type parameter file.

    ``variant`` selects the "low", "central" or "high" value of every parameter.
    ``penalty`` is what a caught attacker loses (K in the design notes) and
    ``budget`` the expected number of audits per round.

    Hint: start with expected damage if an attack goes unaudited, then ask what
    changes when an audit happens but does not always detect the attack.
    """
    raise NotImplementedError("milestone for the project author")


def write_game_toml(game: AuditGame, path: str | Path) -> None:
    """Write ``game`` in the TOML format of ``configs/games/`` so experiments can load it."""
    raise NotImplementedError("milestone for the project author")
