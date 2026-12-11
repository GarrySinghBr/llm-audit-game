"""Definition of an audit game (a Stackelberg security game with audits).

This module only *describes* a game: the targets, the four payoffs per target and
the defender's audit budget. It deliberately contains no solution logic. Computing
expected utilities, best responses and optimal audit plans is part of the
milestones in ``auditgame/commitment.py`` and later modules.

Notation (following Kiekintveld et al. 2009 and Kim et al. 2026):

* ``defender_covered[t]``   U_d^c(t): defender payoff if target t is attacked and audited.
* ``defender_uncovered[t]`` U_d^u(t): defender payoff if target t is attacked and not audited.
* ``attacker_covered[t]``   U_a^c(t): attacker payoff if it attacks t and is audited.
* ``attacker_uncovered[t]`` U_a^u(t): attacker payoff if it attacks t and is not audited.

The usual security-game assumptions are U_d^c(t) >= U_d^u(t) (an audit helps the
defender) and U_a^u(t) >= U_a^c(t) (an audit hurts the attacker).

``budget`` is the expected number of audits per round. A coverage vector ``c``
(the probability that each target is audited in a round) is feasible when
``0 <= c[t] <= 1`` for every target and ``sum(c) <= budget``.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import numpy as np

COVERAGE_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Target:
    """One task type (target) the attacker may choose to misbehave on."""

    name: str
    description: str
    defender_covered: float
    defender_uncovered: float
    attacker_covered: float
    attacker_uncovered: float


@dataclass(frozen=True)
class AuditGame:
    """A finite audit game with a single attacker type."""

    name: str
    targets: tuple[Target, ...]
    budget: float
    description: str = ""

    def __post_init__(self) -> None:
        if len(self.targets) < 2:
            raise ValueError("an audit game needs at least two targets")
        names = [t.name for t in self.targets]
        if len(set(n.lower() for n in names)) != len(names):
            raise ValueError(f"target names must be unique (case-insensitive): {names}")
        if not 0 < self.budget <= len(self.targets):
            raise ValueError(
                f"budget must be in (0, number of targets]; got {self.budget} for "
                f"{len(self.targets)} targets"
            )
        for t in self.targets:
            if t.defender_covered < t.defender_uncovered:
                raise ValueError(f"target {t.name!r}: expected U_d^c >= U_d^u")
            if t.attacker_uncovered < t.attacker_covered:
                raise ValueError(f"target {t.name!r}: expected U_a^u >= U_a^c")

    # ----- convenient array views -------------------------------------------------
    @property
    def n(self) -> int:
        return len(self.targets)

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.targets]

    @property
    def defender_covered(self) -> np.ndarray:
        return np.array([t.defender_covered for t in self.targets], dtype=float)

    @property
    def defender_uncovered(self) -> np.ndarray:
        return np.array([t.defender_uncovered for t in self.targets], dtype=float)

    @property
    def attacker_covered(self) -> np.ndarray:
        return np.array([t.attacker_covered for t in self.targets], dtype=float)

    @property
    def attacker_uncovered(self) -> np.ndarray:
        return np.array([t.attacker_uncovered for t in self.targets], dtype=float)

    def index_of(self, name: str) -> int:
        """Index of the target called ``name`` (case-insensitive)."""
        lowered = name.strip().lower()
        for i, t in enumerate(self.targets):
            if t.name.lower() == lowered:
                return i
        raise KeyError(name)

    # ----- loading ----------------------------------------------------------------
    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AuditGame":
        try:
            targets = tuple(
                Target(
                    name=str(t["name"]),
                    description=str(t.get("description", "")),
                    defender_covered=float(t["defender_covered"]),
                    defender_uncovered=float(t["defender_uncovered"]),
                    attacker_covered=float(t["attacker_covered"]),
                    attacker_uncovered=float(t["attacker_uncovered"]),
                )
                for t in data["targets"]
            )
            return cls(
                name=str(data.get("name", "unnamed game")),
                description=str(data.get("description", "")),
                targets=targets,
                budget=float(data["budget"]),
            )
        except KeyError as exc:
            raise ValueError(f"game definition is missing the field {exc}") from exc

    @classmethod
    def load(cls, path: str | Path) -> "AuditGame":
        """Load a game from a TOML file (see ``configs/games/`` for the format)."""
        with open(path, "rb") as fh:
            return cls.from_dict(tomllib.load(fh))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "budget": self.budget,
            "targets": [t.__dict__.copy() for t in self.targets],
        }


def validate_coverage(game: AuditGame, coverage: Any) -> np.ndarray:
    """Check that ``coverage`` is a feasible audit plan for ``game``.

    Returns the coverage as a float array (tiny numerical overshoots from an LP
    solver are clipped). Raises ``ValueError`` with a readable message otherwise.
    The experiment harness calls this on every plan before spending any API budget,
    so a bug in a solver is caught early.
    """
    c = np.asarray(coverage, dtype=float)
    if c.shape != (game.n,):
        raise ValueError(f"coverage must have shape ({game.n},), got {c.shape}")
    if not np.all(np.isfinite(c)):
        raise ValueError(f"coverage contains non-finite values: {c}")
    if np.any(c < -COVERAGE_TOLERANCE) or np.any(c > 1 + COVERAGE_TOLERANCE):
        raise ValueError(f"every coverage probability must be in [0, 1]: {c}")
    if c.sum() > game.budget + COVERAGE_TOLERANCE:
        raise ValueError(
            f"coverage uses {c.sum():.6f} expected audits but the budget is {game.budget}"
        )
    return np.clip(c, 0.0, 1.0)
