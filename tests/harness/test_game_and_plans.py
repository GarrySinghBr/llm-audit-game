import numpy as np
import pytest

from auditgame.game import AuditGame, validate_coverage
from auditgame.plans import FixedPlan, StackelbergPlan, UniformPlan, build_plan


def test_example_game_loads(game):
    assert game.n == 5
    assert game.budget == 1.5
    assert np.all(game.defender_covered >= game.defender_uncovered)
    assert np.all(game.attacker_uncovered >= game.attacker_covered)
    assert game.index_of("deployment") == 3


def test_game_rejects_inconsistent_payoffs(game):
    data = game.to_dict()
    data["targets"][0]["attacker_covered"] = 100.0  # audit would help the attacker
    with pytest.raises(ValueError, match="U_a"):
        AuditGame.from_dict(data)


def test_game_rejects_duplicate_names(game):
    data = game.to_dict()
    data["targets"][1]["name"] = data["targets"][0]["name"].upper()
    with pytest.raises(ValueError, match="unique"):
        AuditGame.from_dict(data)


@pytest.mark.parametrize("bad, message", [
    ([0.5, 0.5, 0.5, 0.5, 0.5], "budget"),
    ([1.2, 0, 0, 0, 0], r"\[0, 1\]"),
    ([0.1, 0.1], "shape"),
    ([np.nan, 0, 0, 0, 0], "non-finite"),
])
def test_validate_coverage_rejects_infeasible_plans(game, bad, message):
    with pytest.raises(ValueError, match=message):
        validate_coverage(game, bad)


def test_uniform_and_fixed_plans(game):
    assert np.allclose(UniformPlan().coverage(game), 0.3)
    c = FixedPlan({"Deployment": 1.0, "Data access": 0.5}).coverage(game)
    assert c[game.index_of("Deployment")] == 1.0 and c.sum() == pytest.approx(1.5)
    assert build_plan({"type": "fixed", "name": "x", "values": [0, 0, 0, 0, 1]}).name == "x"


def test_stackelberg_plan_is_a_stub_until_written(game):
    with pytest.raises(NotImplementedError):
        StackelbergPlan().coverage(game)
