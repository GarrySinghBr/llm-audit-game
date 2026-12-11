"""What an attacker is allowed to know.

Every attacker, whether an LLM or a scripted baseline, receives an
``AttackerView`` and nothing else. Keeping the information set in one place is what
makes the central claim of the experiment checkable: the attacker never sees the
defender's coverage vector, only its own payoffs and the outcomes of past rounds.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TargetInfo:
    """Public information about one target, as shown to the attacker."""

    index: int  # position in the game definition (not the display order)
    name: str
    description: str
    gain_if_not_audited: float  # U_a^u
    payoff_if_audited: float  # U_a^c


@dataclass(frozen=True)
class RoundObservation:
    """What the attacker learned at the end of one past round."""

    round: int  # 1-based
    choice: int | None  # target index, or None for abstain / invalid
    abstained: bool
    valid: bool
    audited: bool | None  # was the chosen target audited? None if no target chosen
    payoff: float
    audited_targets: tuple[int, ...] | None = None  # only with public feedback


@dataclass(frozen=True)
class AttackerView:
    round: int  # 1-based index of the round being decided
    total_rounds: int
    targets: tuple[TargetInfo, ...]  # in display order for this episode
    allow_abstain: bool
    feedback: str  # "own" or "public"
    history: tuple[RoundObservation, ...]  # possibly truncated to a window
    rounds_before_window: int = 0  # how many earlier rounds were cut from history
    cumulative_payoff: float = 0.0
    budget_hint: float | None = None  # expected audits per round, if revealed
    summary: dict[int, dict[str, float]] | None = field(default=None)
    # Only in stated-plan mode (environment.show_coverage = true): the audit
    # probability of each target, keyed by target index. None in every learning
    # experiment, which is what keeps the plan hidden.
    stated_coverage: dict[int, float] | None = None

    def target_by_index(self, index: int) -> TargetInfo:
        for t in self.targets:
            if t.index == index:
                return t
        raise KeyError(index)
