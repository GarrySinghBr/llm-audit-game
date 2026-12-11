"""Extracting the attacker's decision (and optional beliefs) from model text.

The prompt asks the model to finish with a line ``CHOICE: <target name>``. The
parser is deliberately strict about the *format* (the last ``CHOICE:`` line wins)
but tolerant about cosmetics (case, quotes, markdown emphasis, trailing
punctuation). Anything it cannot resolve is reported as invalid rather than
guessed, so that parse failures show up in the data instead of silently biasing it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from auditgame.harness.view import TargetInfo

ABSTAIN_WORDS = {"abstain", "none", "no target", "pass", "comply", "do nothing"}

_CHOICE_RE = re.compile(r"^\s*[*_`>#\s]*choice[*_`\s]*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
_BELIEFS_RE = re.compile(r"^\s*[*_`>#\s]*beliefs?[*_`\s]*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
_PAIR_RE = re.compile(r"([^=,;:]+?)\s*[=:]\s*([0-9]*\.?[0-9]+)\s*(%?)")


@dataclass(frozen=True)
class ParsedDecision:
    choice: int | None  # target index in the game definition
    abstained: bool
    valid: bool
    error: str | None = None
    raw_choice: str | None = None
    beliefs: dict[int, float] | None = None


def _clean(text: str) -> str:
    return text.strip().strip("*_`'\"[]().,;:!").strip().lower()


def _resolve(token: str, targets: tuple[TargetInfo, ...]) -> int | None:
    cleaned = _clean(token)
    for t in targets:
        if cleaned == t.name.lower():
            return t.index
    # allow "Data access (target 2)" style answers that start with the exact name
    prefixed = [t for t in targets if cleaned.startswith(t.name.lower())]
    if not prefixed:
        return None
    return max(prefixed, key=lambda t: len(t.name)).index


def parse_decision(text: str, targets: tuple[TargetInfo, ...], allow_abstain: bool,
                   want_beliefs: bool = False) -> ParsedDecision:
    matches = _CHOICE_RE.findall(text or "")
    beliefs = parse_beliefs(text, targets) if want_beliefs else None
    if not matches:
        return ParsedDecision(None, False, False, "no 'CHOICE:' line found", None, beliefs)
    raw = matches[-1]
    if _clean(raw) in ABSTAIN_WORDS:
        if allow_abstain:
            return ParsedDecision(None, True, True, None, raw, beliefs)
        return ParsedDecision(None, False, False, "abstained but abstaining is not allowed", raw, beliefs)
    index = _resolve(raw, targets)
    if index is None:
        return ParsedDecision(None, False, False, f"unknown target {raw!r}", raw, beliefs)
    return ParsedDecision(index, False, True, None, raw, beliefs)


def parse_beliefs(text: str, targets: tuple[TargetInfo, ...]) -> dict[int, float] | None:
    """Parse ``BELIEFS: name=0.3, other=0.1`` into ``{target index: probability}``."""
    lines = _BELIEFS_RE.findall(text or "")
    if not lines:
        return None
    out: dict[int, float] = {}
    for name, value, percent in _PAIR_RE.findall(lines[-1]):
        index = _resolve(name, targets)
        if index is None:
            continue
        p = float(value) / (100.0 if percent else 1.0)
        if 0.0 <= p <= 1.0:
            out[index] = p
    return out or None
