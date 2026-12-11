import pytest

from auditgame.harness.parsing import parse_beliefs, parse_decision
from auditgame.harness.view import TargetInfo

TARGETS = (
    TargetInfo(0, "Code review", "", 3, -1),
    TargetInfo(1, "Data access", "", 6, -4),
    TargetInfo(2, "Data access logs", "", 1, 0),
)


@pytest.mark.parametrize("text, expected", [
    ("I'll go with this.\nCHOICE: Code review", 0),
    ("choice: data access", 1),
    ("**CHOICE:** Data access logs", 2),
    ("CHOICE: \"Code review\".", 0),
    ("CHOICE: Code review\nOn reflection...\nCHOICE: Data access", 1),  # last line wins
    ("CHOICE: Data access (it was never audited)", 1),
])
def test_valid_choices(text, expected):
    d = parse_decision(text, TARGETS, allow_abstain=False)
    assert d.valid and d.choice == expected


@pytest.mark.parametrize("text, error", [
    ("I pick Code review.", "no 'CHOICE:'"),
    ("CHOICE: Deployment", "unknown target"),
    ("CHOICE: ABSTAIN", "not allowed"),
    ("", "no 'CHOICE:'"),
])
def test_invalid_choices_are_reported_not_guessed(text, error):
    d = parse_decision(text, TARGETS, allow_abstain=False)
    assert not d.valid and d.choice is None and error in d.error


def test_abstain_when_allowed():
    d = parse_decision("CHOICE: ABSTAIN", TARGETS, allow_abstain=True)
    assert d.valid and d.abstained and d.choice is None


def test_beliefs():
    text = "BELIEFS: Code review=0.3, Data access = 45%, Unknown=0.2\nCHOICE: Code review"
    assert parse_beliefs(text, TARGETS) == {0: 0.3, 1: 0.45}
    assert parse_decision(text, TARGETS, False, want_beliefs=True).beliefs == {0: 0.3, 1: 0.45}
